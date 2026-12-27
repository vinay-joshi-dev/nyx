"""Orchestrates LangGraph execution, PostgreSQL checkpointing, artifact persistence, and live SSE events."""

import logging
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.schemas import ResearchGraphState
from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.db.session import AsyncSessionLocal
from app.graphs.research_graph import WorkflowPausedError, build_research_graph
from app.models.evidence import Claim, ClaimSource, Evidence, ResearchSource
from app.models.report import ReportSection, ResearchReport
from app.models.research import AgentExecution, ResearchSession, ResearchTask
from app.repositories.research_repo import ResearchRepository
from app.repositories.user_repo import UserRepository
from app.services.event_bus import broker
from app.services.llm.provider import ProviderRuntimeConfig

logger = logging.getLogger(__name__)
_shared_memory_saver = MemorySaver()


@asynccontextmanager
async def get_checkpointer():
    """Yield AsyncPostgresSaver when running on PostgreSQL, else in-memory checkpointer."""
    settings = get_settings()
    if settings.database_url.startswith("postgresql") and settings.app_env != "test":
        try:
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

            async with AsyncPostgresSaver.from_conn_string(settings.sync_database_url) as saver:
                await saver.setup()
                yield saver
                return
        except Exception as exc:
            logger.warning("Falling back to MemorySaver checkpointer: %s", exc)
    yield _shared_memory_saver


async def _load_runtime_config(db: AsyncSession, user_id: uuid.UUID) -> ProviderRuntimeConfig:
    user_repo = UserRepository(db)
    user_settings = await user_repo.get_settings(user_id)
    keys = await user_repo.list_api_keys(user_id)
    decrypted_keys: dict[str, str] = {}
    for k in keys:
        if k.is_active:
            try:
                decrypted_keys[k.provider] = decrypt_secret(k.encrypted_key)
            except Exception:
                pass

    cfg = get_settings()
    return ProviderRuntimeConfig(
        default_provider=user_settings.default_provider if user_settings else cfg.default_llm_provider,
        planning_model=user_settings.planning_model if user_settings else cfg.planning_model,
        query_model=user_settings.query_model if user_settings else cfg.query_model,
        extraction_model=user_settings.extraction_model if user_settings else cfg.extraction_model,
        verification_model=user_settings.verification_model if user_settings else cfg.verification_model,
        synthesis_model=user_settings.synthesis_model if user_settings else cfg.synthesis_model,
        api_keys=decrypted_keys,
        openai_compatible_base_url=cfg.openai_compatible_base_url,
    )


async def _emit_event(
    db: AsyncSession,
    session_id: uuid.UUID,
    event_type: str,
    node_name: str | None,
    payload: dict[str, Any],
) -> None:
    repo = ResearchRepository(db)
    ev = await repo.append_event(session_id, event_type, node_name, payload)
    await db.commit()
    await broker.publish_event(
        str(session_id),
        {
            "id": str(ev.id),
            "session_id": str(session_id),
            "sequence": ev.sequence,
            "event_type": ev.event_type,
            "node_name": ev.node_name,
            "payload": ev.payload,
            "created_at": ev.created_at.isoformat(),
        },
    )


async def _persist_node_artifacts(
    db: AsyncSession,
    session: ResearchSession,
    node_name: str,
    output: dict[str, Any],
) -> None:
    """Persist structured node outputs into relational tables for live UI queries."""
    repo = ResearchRepository(db)

    if node_name == "research_planner" and output.get("plan"):
        plan_data = output["plan"]
        if plan_data.get("title"):
            session.title = str(plan_data["title"])[:240]
        await repo.upsert_plan(
            session_id=session.id,
            objectives=plan_data.get("objectives", []),
            subtopics=plan_data.get("subtopics", []),
            research_questions=plan_data.get("research_questions", []),
            search_strategy=plan_data.get("search_strategy", {}),
            evidence_requirements=plan_data.get("evidence_requirements", []),
            approved=not session.require_plan_approval,
        )
        await _emit_event(db, session.id, "plan_generated", node_name, {"plan": plan_data})

    elif node_name == "query_generator" and output.get("queries"):
        await db.execute(delete(ResearchTask).where(ResearchTask.session_id == session.id))
        for q in output["queries"]:
            db.add(
                ResearchTask(
                    session_id=session.id,
                    task_type="search_query",
                    query_text=q["query"],
                    subtopic=q.get("subtopic"),
                    status="pending",
                )
            )
        await db.flush()

    elif node_name == "web_search":
        tasks = list(
            (await db.scalars(select(ResearchTask).where(ResearchTask.session_id == session.id))).all()
        )
        results = output.get("search_results") or []
        for t in tasks:
            t.status = "completed"
            t.result_count = sum(1 for r in results if r.get("query") == t.query_text)

    elif node_name in {"source_extraction", "source_quality_evaluator", "evidence_deduplication"}:
        sources_data = output.get("sources") or []
        if sources_data:
            await db.execute(delete(ResearchSource).where(ResearchSource.session_id == session.id))
            await db.flush()
            id_map: dict[str, uuid.UUID] = {}
            for s in sources_data:
                row_id = uuid.uuid4()
                id_map[s["source_id"]] = row_id
                pub_dt = None
                if s.get("published_at"):
                    try:
                        pub_dt = datetime.fromisoformat(str(s["published_at"]))
                    except ValueError:
                        pub_dt = None
                db.add(
                    ResearchSource(
                        id=row_id,
                        session_id=session.id,
                        user_id=session.user_id,
                        url=s["url"],
                        canonical_url=s["canonical_url"],
                        domain=s["domain"],
                        title=s["title"][:512],
                        author=s.get("author"),
                        published_at=pub_dt,
                        source_type=s.get("source_type", "unknown"),
                        content_hash=s["content_hash"],
                        raw_excerpt=s.get("raw_excerpt", ""),
                        clean_text=s.get("clean_text", ""),
                        is_duplicate=bool(s.get("is_duplicate", False)),
                        duplicate_of_id=id_map.get(s.get("duplicate_of_id") or ""),
                        quality_score=float(s.get("quality_score", 0.0)),
                        quality_factors=s.get("quality_factors", {}),
                        quality_limitations=s.get("quality_limitations", ""),
                        robots_allowed=bool(s.get("robots_allowed", True)),
                        retrieval_status=s.get("retrieval_status", "extracted"),
                    )
                )
            await db.flush()

            for ev in output.get("evidences") or []:
                mapped_src = id_map.get(ev["source_id"])
                if mapped_src:
                    db.add(
                        Evidence(
                            session_id=session.id,
                            source_id=mapped_src,
                            snippet=ev["snippet"],
                            context_heading=ev.get("context_heading"),
                            relevance_score=float(ev.get("relevance_score", 0.0)),
                            embedding=ev.get("embedding"),
                            content_hash=ev["content_hash"],
                        )
                    )
            await db.flush()
            # Store source_id -> DB UUID mapping on session token_usage metadata for downstream claim links
            meta = dict(session.token_usage or {})
            meta["source_uuid_map"] = {k: str(v) for k, v in id_map.items()}
            session.token_usage = meta
            await _emit_event(
                db,
                session.id,
                "source_discovered",
                node_name,
                {"source_count": len(sources_data), "unique_count": sum(1 for s in sources_data if not s.get("is_duplicate"))},
            )

    elif node_name in {"claim_extraction", "cross_verification", "conflict_detection"}:
        claims_data = output.get("claims")
        if claims_data is not None:
            await db.execute(delete(Claim).where(Claim.session_id == session.id))
            await db.flush()
            src_uuid_map = (session.token_usage or {}).get("source_uuid_map", {})
            conflicts_data = output.get("conflicts") or []
            for c in claims_data:
                claim_row = Claim(
                    session_id=session.id,
                    claim_code=c["claim_code"],
                    claim_text=c["claim_text"],
                    verification_status=c.get("verification_status", "unverified"),
                    confidence=float(c.get("confidence", 0.0)),
                    confidence_rationale=c.get("confidence_rationale", ""),
                    conflict_details={"conflicts": conflicts_data} if node_name == "conflict_detection" else {},
                )
                db.add(claim_row)
                await db.flush()
                for sid in c.get("source_ids", []):
                    mapped = src_uuid_map.get(sid)
                    if mapped:
                        db.add(
                            ClaimSource(
                                claim_id=claim_row.id,
                                source_id=uuid.UUID(mapped),
                                stance="supports",
                                excerpt=(c.get("evidence_snippets") or [""])[0][:800],
                            )
                        )
                for sid in c.get("contradicting_source_ids", []):
                    mapped = src_uuid_map.get(sid)
                    if mapped:
                        db.add(
                            ClaimSource(
                                claim_id=claim_row.id,
                                source_id=uuid.UUID(mapped),
                                stance="contradicts",
                                excerpt="",
                            )
                        )
            await db.flush()
            if node_name in {"claim_extraction", "cross_verification"}:
                await _emit_event(
                    db,
                    session.id,
                    "claim_extracted",
                    node_name,
                    {"claim_count": len(claims_data)},
                )
            if node_name == "conflict_detection" and conflicts_data:
                await _emit_event(
                    db,
                    session.id,
                    "conflict_detected",
                    node_name,
                    {"conflict_count": len(conflicts_data), "conflicts": conflicts_data},
                )

    elif node_name == "citation_validator" and output.get("citation_validation"):
        await _emit_event(
            db,
            session.id,
            "citation_validated",
            node_name,
            output["citation_validation"],
        )

    elif node_name == "report_generator" and output.get("final_report"):
        rep_data = output["final_report"]
        src_uuid_map: dict[str, str] = (session.token_usage or {}).get("source_uuid_map", {})

        def _rewrite_citations(text: str) -> str:
            for temp_id, db_id in src_uuid_map.items():
                text = text.replace(f"[src:{temp_id}]", f"[src:{db_id}]")
            return text

        existing_rep = await db.scalar(
            select(ResearchReport).where(ResearchReport.session_id == session.id)
        )
        if existing_rep:
            await db.delete(existing_rep)
            await db.flush()

        report = ResearchReport(
            session_id=session.id,
            user_id=session.user_id,
            title=rep_data["title"][:300],
            language=rep_data.get("language", session.report_language),
            executive_summary=_rewrite_citations(rep_data["executive_summary"]),
            methodology=rep_data["methodology"],
            limitations=rep_data["limitations"],
            conclusions=_rewrite_citations(rep_data["conclusions"]),
            charts_data=rep_data.get("charts_data", []),
            citation_validation_summary=rep_data.get("citation_validation_summary", {}),
            translated_versions={},
            markdown_content=_rewrite_citations(rep_data.get("markdown_content", "")),
        )
        db.add(report)
        await db.flush()

        for sec in rep_data.get("sections", []):
            rewritten_citations = [
                {"source_id": src_uuid_map.get(c.get("source_id", ""), c.get("source_id", ""))}
                for c in sec.get("citations", [])
            ]
            db.add(
                ReportSection(
                    report_id=report.id,
                    section_key=sec["section_key"],
                    title=sec["title"],
                    order_index=sec["order_index"],
                    content_markdown=_rewrite_citations(sec["content_markdown"]),
                    citations=rewritten_citations,
                )
            )
        await db.flush()
        await _emit_event(
            db,
            session.id,
            "report_ready",
            node_name,
            {"report_id": str(report.id), "title": report.title},
        )


async def execute_research_session(
    session_id: uuid.UUID,
    *,
    resume: bool = False,
    approve_plan: bool = False,
) -> None:
    """Execute or resume a LangGraph research session with full checkpointing and event streaming."""
    async with AsyncSessionLocal() as db:
        repo = ResearchRepository(db)
        session = await repo.get_session(session_id)
        if not session:
            return
        if session.status == "cancelled":
            return

        session.status = "running"
        session.error_message = None
        if not session.started_at:
            session.started_at = datetime.now(UTC)
        await db.commit()

        await _emit_event(
            db,
            session_id,
            "session_status",
            session.current_node,
            {"status": "running", "resumed": resume},
        )

        runtime = await _load_runtime_config(db, session.user_id)
        thread_config = {"configurable": {"thread_id": session.langgraph_thread_id}}

    active_execution_ids: dict[str, uuid.UUID] = {}

    async def on_node_start(node_name: str, agent_label: str, state: dict[str, Any], _: int) -> None:
        async with AsyncSessionLocal() as db:
            sess = await db.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
            if sess:
                sess.current_node = node_name
            exec_row = AgentExecution(
                session_id=session_id,
                node_name=node_name,
                agent_name=agent_label,
                status="started",
                attempt=1,
                input_summary={"question": state.get("question", "")[:160]},
                output_summary={},
                started_at=datetime.now(UTC),
            )
            db.add(exec_row)
            await db.flush()
            active_execution_ids[node_name] = exec_row.id
            await _emit_event(
                db,
                session_id,
                "node_started",
                node_name,
                {"agent_name": agent_label, "node_name": node_name},
            )

    async def on_node_complete(
        node_name: str, agent_label: str, result: dict[str, Any], duration_ms: int
    ) -> None:
        async with AsyncSessionLocal() as db:
            sess = await db.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
            if not sess:
                return
            exec_id = active_execution_ids.get(node_name)
            if exec_id:
                exec_row = await db.scalar(select(AgentExecution).where(AgentExecution.id == exec_id))
                if exec_row:
                    exec_row.status = "completed"
                    exec_row.duration_ms = duration_ms
                    exec_row.completed_at = datetime.now(UTC)
                    exec_row.output_summary = {
                        "keys": list(result.keys()),
                        "duration_ms": duration_ms,
                    }

            if "tokens_input" in result or "tokens_output" in result:
                usage = dict(sess.token_usage or {})
                usage["tokens_input"] = int(result.get("tokens_input", usage.get("tokens_input", 0)))
                usage["tokens_output"] = int(result.get("tokens_output", usage.get("tokens_output", 0)))
                sess.token_usage = usage
                sess.estimated_cost_usd = float(result.get("estimated_cost_usd", sess.estimated_cost_usd))

            await _persist_node_artifacts(db, sess, node_name, result)
            await _emit_event(
                db,
                session_id,
                "node_completed",
                node_name,
                {
                    "agent_name": agent_label,
                    "node_name": node_name,
                    "duration_ms": duration_ms,
                },
            )

    async def control_check() -> str | None:
        async with AsyncSessionLocal() as db:
            status_val = await db.scalar(
                select(ResearchSession.status).where(ResearchSession.id == session_id)
            )
            if status_val in {"paused", "cancelled"}:
                return status_val
            return None

    try:
        async with get_checkpointer() as checkpointer:
            compiled = build_research_graph(
                runtime=runtime,
                checkpointer=checkpointer,
                on_node_start=on_node_start,
                on_node_complete=on_node_complete,
                control_check=control_check,
            )

            async with AsyncSessionLocal() as db:
                sess = await db.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
                assert sess is not None
                initial_state: ResearchGraphState = {
                    "session_id": str(sess.id),
                    "user_id": str(sess.user_id),
                    "question": sess.question,
                    "depth": sess.depth,
                    "report_language": sess.report_language,
                    "max_sources": sess.max_sources,
                    "date_range_start": sess.date_range_start.isoformat() if sess.date_range_start else None,
                    "date_range_end": sess.date_range_end.isoformat() if sess.date_range_end else None,
                    "source_preferences": sess.source_preferences or {},
                    "instructions": sess.instructions,
                    "require_plan_approval": sess.require_plan_approval,
                    "plan_approved": approve_plan or (not sess.require_plan_approval),
                    "synthesis_attempts": 0,
                    "tokens_input": 0,
                    "tokens_output": 0,
                    "estimated_cost_usd": 0.0,
                }

            if resume:
                existing_snapshot = await compiled.aget_state(thread_config)
                if existing_snapshot and existing_snapshot.values:
                    if approve_plan:
                        await compiled.aupdate_state(
                            thread_config,
                            {"plan_approved": True},
                            as_node="research_planner",
                        )
                    final_state = await compiled.ainvoke(None, config=thread_config)
                else:
                    final_state = await compiled.ainvoke(initial_state, config=thread_config)
            else:
                final_state = await compiled.ainvoke(initial_state, config=thread_config)

        async with AsyncSessionLocal() as db:
            sess = await db.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
            if sess:
                if sess.require_plan_approval and not final_state.get("plan_approved"):
                    sess.status = "awaiting_approval"
                    await _emit_event(
                        db,
                        session_id,
                        "session_status",
                        "research_planner",
                        {"status": "awaiting_approval"},
                    )
                else:
                    sess.status = "completed"
                    sess.completed_at = datetime.now(UTC)
                    await _emit_event(
                        db,
                        session_id,
                        "session_status",
                        "report_generator",
                        {"status": "completed"},
                    )

    except WorkflowPausedError as exc:
        async with AsyncSessionLocal() as db:
            sess = await db.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
            if sess:
                sess.status = exc.target_status
                await _emit_event(
                    db,
                    session_id,
                    "session_status",
                    sess.current_node,
                    {"status": exc.target_status},
                )

    except Exception as exc:
        logger.exception("Research session %s failed: %s", session_id, exc)
        async with AsyncSessionLocal() as db:
            sess = await db.scalar(select(ResearchSession).where(ResearchSession.id == session_id))
            if sess:
                sess.status = "failed"
                sess.error_message = str(exc)[:1500]
                await _emit_event(
                    db,
                    session_id,
                    "error",
                    sess.current_node,
                    {"status": "failed", "message": str(exc)[:500]},
                )
