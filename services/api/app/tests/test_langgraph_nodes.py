"""Tests for LangGraph research workflow nodes, citation validation loop, checkpoints, and failures."""

from datetime import UTC, datetime
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel

from app.agents.collection_nodes import run_evidence_deduplication
from app.agents.schemas import (
    BatchQualityOutput,
    CitationJudgmentItem,
    CitationJudgmentOutput,
    ClaimExtractionOutput,
    ClaimVerificationItemOutput,
    ConflictDetectionOutput,
    ConflictItemOutput,
    CrossVerificationOutput,
    ExtractedClaimOutput,
    QueryGeneratorOutput,
    QueryItemOutput,
    ResearchPlanOutput,
    ResearchSynthesisOutput,
    SourceQualityAssessmentOutput,
)
from app.graphs.research_graph import WorkflowPausedError, build_research_graph
from app.services.extractor import ExtractedSourceData
from app.services.llm.provider import ProviderRuntimeConfig
from app.services.search.tavily import SearchProvider, SearchResultItem


class FakeStructuredRunnable:
    def __init__(self, schema: type[BaseModel], resolver):
        self.schema = schema
        self.resolver = resolver

    async def ainvoke(self, messages: list[Any]) -> dict[str, Any]:
        prompt_text = "\n".join(str(m.content) for m in messages)
        parsed = self.resolver(self.schema, prompt_text)
        return {"parsed": parsed, "raw": None}


class FakeChatModel:
    model_name = "fake-model"

    def __init__(self, resolver):
        self.resolver = resolver

    def with_structured_output(self, schema: type[BaseModel], include_raw: bool = True):
        return FakeStructuredRunnable(schema, self.resolver)


class FakeSearchProvider(SearchProvider):
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    async def search(self, query: str, **kwargs: Any) -> list[SearchResultItem]:
        if self.fail:
            raise RuntimeError("Search provider unavailable (503)")
        return [
            SearchResultItem(
                url="https://official.example.org/ev-report-2026",
                canonical_url="https://official.example.org/ev-report-2026",
                domain="official.example.org",
                title="EV Adoption Report 2026",
                snippet="Electric two-wheeler sales reached 1.1 million units in FY26.",
                raw_content="Electric two-wheeler sales reached 1.1 million units in FY26 across India. " * 4,
                published_at=datetime(2026, 5, 1, tzinfo=UTC),
                score=0.95,
                query=query,
            ),
            SearchResultItem(
                url="https://analyst.example.com/ev-market-outlook",
                canonical_url="https://analyst.example.com/ev-market-outlook",
                domain="analyst.example.com",
                title="Analyst EV Outlook",
                snippet="Independent analysts estimate two-wheeler EV sales at 920,000 units due to subsidy cuts.",
                raw_content="Independent analysts estimate two-wheeler EV sales at 920,000 units due to subsidy cuts. " * 4,
                published_at=datetime(2026, 6, 10, tzinfo=UTC),
                score=0.88,
                query=query,
            ),
        ]


async def fake_fetch(url: str, **kwargs: Any) -> ExtractedSourceData:
    raw = kwargs.get("fallback_raw_content") or kwargs.get("fallback_snippet") or ""
    return ExtractedSourceData(
        url=url,
        canonical_url=url,
        domain=url.split("/")[2],
        title=kwargs.get("fallback_title", "Source"),
        author="Research Desk",
        published_at=kwargs.get("fallback_published_at"),
        clean_text=raw,
        raw_excerpt=raw[:400],
        content_hash=f"hash-{hash(raw)}",
        robots_allowed=True,
        retrieval_status="extracted",
    )


def _make_resolver(fail_first_citation_check: bool = False):
    state_tracker = {"synthesis_calls": 0, "source_ids": []}

    def resolve(schema: type[BaseModel], prompt: str) -> BaseModel:
        if schema is ResearchPlanOutput:
            return ResearchPlanOutput(
                title="India EV Market Assessment",
                objectives=["Quantify FY26 EV adoption", "Identify policy conflicts"],
                subtopics=["Two-wheeler adoption", "Subsidy impacts"],
                research_questions=["What were FY26 EV sales?", "How did subsidy shifts affect demand?"],
                search_strategy={"focus": "official and analyst reports"},
                evidence_requirements=["Independent corroboration", "Primary official sales filings"],
            )
        if schema is QueryGeneratorOutput:
            return QueryGeneratorOutput(
                queries=[
                    QueryItemOutput(query="India EV sales FY26 official", subtopic="Adoption", rationale="Official data"),
                    QueryItemOutput(query="India EV subsidy cut impact", subtopic="Policy", rationale="Divergent views"),
                ]
            )
        if schema is BatchQualityOutput:
            import re

            sids = re.findall(r"Source ID:\s*(src_[a-f0-9]+)", prompt)
            state_tracker["source_ids"] = sids
            return BatchQualityOutput(
                assessments=[
                    SourceQualityAssessmentOutput(
                        source_id=sid,
                        source_type="official" if idx == 0 else "secondary",
                        authority_score=0.9 if idx == 0 else 0.75,
                        relevance_score=0.92,
                        recency_score=0.9,
                        primary_evidence_score=0.85 if idx == 0 else 0.5,
                        corroboration_potential=0.8,
                        content_quality_score=0.85,
                        limitations="Sample limitation noted.",
                    )
                    for idx, sid in enumerate(sids)
                ]
            )
        if schema is ClaimExtractionOutput:
            sids = state_tracker["source_ids"]
            return ClaimExtractionOutput(
                claims=[
                    ExtractedClaimOutput(
                        claim_text="EV two-wheeler sales were reported between 920,000 and 1.1 million units in FY26.",
                        source_ids=sids[:2] if len(sids) >= 2 else sids,
                        evidence_snippets=["Electric two-wheeler sales reached 1.1 million units in FY26."],
                        confidence=0.82,
                        confidence_rationale="Supported with variance across two reports.",
                    )
                ]
            )
        if schema is CrossVerificationOutput:
            return CrossVerificationOutput(
                results=[
                    ClaimVerificationItemOutput(
                        claim_code="CLM-001",
                        verification_status="partially_supported",
                        confidence=0.78,
                        rationale="Figures diverge between official and analyst estimates.",
                        supporting_source_ids=state_tracker["source_ids"][:1],
                        contradicting_source_ids=state_tracker["source_ids"][1:2],
                    )
                ]
            )
        if schema is ConflictDetectionOutput:
            sids = state_tracker["source_ids"]
            if len(sids) >= 2:
                return ConflictDetectionOutput(
                    conflicts=[
                        ConflictItemOutput(
                            topic="FY26 EV two-wheeler volume",
                            statement_a="1.1 million units sold",
                            source_ids_a=[sids[0]],
                            date_a="2026-05-01",
                            statement_b="920,000 units sold",
                            source_ids_b=[sids[1]],
                            date_b="2026-06-10",
                            possible_reasons="Subsidy cut timing and registration lag.",
                        )
                    ]
                )
            return ConflictDetectionOutput(conflicts=[])
        if schema is ResearchSynthesisOutput:
            state_tracker["synthesis_calls"] += 1
            sids = state_tracker["source_ids"]
            if fail_first_citation_check and state_tracker["synthesis_calls"] == 1:
                cite = "[src:src_fabricated999]"
            else:
                cite = f"[src:{sids[0]}]" if sids else ""
            return ResearchSynthesisOutput(
                report_title="India EV Market Assessment",
                executive_summary=f"EV adoption accelerated in FY26 {cite}.",
                methodology="Multi-query search with cross-verification.",
                key_findings_markdown=f"- Sales ranged from 920k to 1.1M units {cite}.",
                detailed_analysis_markdown=f"Detailed adoption breakdown {cite}.",
                supporting_evidence_markdown=f"Official filings confirm growth {cite}.",
                contradictory_evidence_markdown=f"Analyst estimates diverge on volume {cite}.",
                important_statistics_markdown=f"1.1M vs 920k units {cite}.",
                limitations="Regional registration lag.",
                conclusions=f"Growth remains strong despite subsidy shifts {cite}.",
                charts=[],
            )
        if schema is CitationJudgmentOutput:
            return CitationJudgmentOutput(
                judgments=[
                    CitationJudgmentItem(
                        citation_source_id=state_tracker["source_ids"][0] if state_tracker["source_ids"] else "src_none",
                        claim_excerpt="EV adoption accelerated",
                        is_supported=True,
                        reason="Matches snippet",
                    )
                ]
            )
        raise AssertionError(f"Unhandled schema {schema}")

    return resolve, state_tracker


@pytest.mark.asyncio
async def test_full_langgraph_workflow_with_citation_retry_and_conflicts() -> None:
    resolver, tracker = _make_resolver(fail_first_citation_check=True)
    graph = build_research_graph(
        runtime=ProviderRuntimeConfig(),
        search_provider=FakeSearchProvider(),
        checkpointer=MemorySaver(),
        llm_override=FakeChatModel(resolver),
        fetch_fn=fake_fetch,
    )
    config = {"configurable": {"thread_id": "test-thread-1"}}
    result = await graph.ainvoke(
        {
            "session_id": "sess-1",
            "user_id": "user-1",
            "question": "Analyze the electric vehicle market in India.",
            "depth": "standard",
            "max_sources": 6,
            "require_plan_approval": False,
            "plan_approved": True,
            "synthesis_attempts": 0,
        },
        config=config,
    )
    assert result["status"] == "completed"
    # First synthesis had fabricated citation -> validator sent it back -> second attempt passed!
    assert tracker["synthesis_calls"] == 2
    assert result["citation_validation"]["passed"] is True
    assert len(result["conflicts"]) == 1
    assert "India EV Market Assessment" in result["final_report"]["title"]


@pytest.mark.asyncio
async def test_hindi_report_generator_outputs_devanagari_headings() -> None:
    from app.agents.synthesis_nodes import run_report_generator

    res = await run_report_generator(
        {
            "question": "भारत में ईवी बाजार का विश्लेषण",
            "report_language": "hi",
            "sources": [],
            "citation_validation": {"passed": True, "total_citations_checked": 0},
            "report_draft": {
                "report_title": "भारत ईवी विश्लेषण",
                "executive_summary": "बिक्री में वृद्धि दर्ज की गई।",
                "methodology": "सत्यापित शोध पद्धति।",
                "key_findings_markdown": "प्रमुख बिंदु।",
                "detailed_analysis_markdown": "विस्तृत विवरण।",
                "supporting_evidence_markdown": "प्रमाण।",
                "contradictory_evidence_markdown": "कोई प्रमुख मतभेद नहीं।",
                "important_statistics_markdown": "आँकड़े।",
                "limitations": "सीमाएँ।",
                "conclusions": "निष्कर्ष।",
                "charts": [],
            },
        }
    )
    assert res["final_report"]["language"] == "hi"
    assert res["final_report"]["sections"][0]["title"] == "मुख्य निष्कर्ष"
    assert "## कार्यकारी सारांश" in res["final_report"]["markdown_content"]


@pytest.mark.asyncio
async def test_human_approval_checkpoint_and_resume() -> None:
    resolver, _ = _make_resolver(fail_first_citation_check=False)
    checkpointer = MemorySaver()
    graph = build_research_graph(
        runtime=ProviderRuntimeConfig(),
        search_provider=FakeSearchProvider(),
        checkpointer=checkpointer,
        llm_override=FakeChatModel(resolver),
        fetch_fn=fake_fetch,
    )
    config = {"configurable": {"thread_id": "test-thread-approval"}}
    paused_state = await graph.ainvoke(
        {
            "session_id": "sess-2",
            "user_id": "user-1",
            "question": "Compare open-source LLMs.",
            "depth": "quick",
            "max_sources": 4,
            "require_plan_approval": True,
            "plan_approved": False,
            "synthesis_attempts": 0,
        },
        config=config,
    )
    assert paused_state["current_node"] == "research_planner"
    assert paused_state.get("final_report") is None

    # Approve and resume from persisted checkpoint
    await graph.aupdate_state(config, {"plan_approved": True}, as_node="research_planner")
    resumed = await graph.ainvoke(None, config=config)
    assert resumed["status"] == "completed"
    assert resumed["final_report"]["title"] == "India EV Market Assessment"


@pytest.mark.asyncio
async def test_search_provider_unavailable_raises_cleanly() -> None:
    resolver, _ = _make_resolver()
    graph = build_research_graph(
        runtime=ProviderRuntimeConfig(),
        search_provider=FakeSearchProvider(fail=True),
        checkpointer=MemorySaver(),
        llm_override=FakeChatModel(resolver),
        fetch_fn=fake_fetch,
    )
    with pytest.raises(RuntimeError, match="All search queries failed"):
        await graph.ainvoke(
            {
                "session_id": "sess-fail",
                "user_id": "user-1",
                "question": "Humanoid robotics trends",
                "depth": "quick",
                "max_sources": 4,
                "require_plan_approval": False,
                "plan_approved": True,
            },
            config={"configurable": {"thread_id": "test-thread-fail"}},
        )


@pytest.mark.asyncio
async def test_pause_signal_interrupts_graph_cleanly() -> None:
    resolver, _ = _make_resolver()
    calls = {"count": 0}

    async def control_check() -> str | None:
        calls["count"] += 1
        return "paused" if calls["count"] >= 2 else None

    graph = build_research_graph(
        runtime=ProviderRuntimeConfig(),
        search_provider=FakeSearchProvider(),
        checkpointer=MemorySaver(),
        llm_override=FakeChatModel(resolver),
        fetch_fn=fake_fetch,
        control_check=control_check,
    )
    with pytest.raises(WorkflowPausedError):
        await graph.ainvoke(
            {
                "session_id": "sess-pause",
                "user_id": "user-1",
                "question": "Space exploration developments",
                "depth": "quick",
                "max_sources": 4,
                "require_plan_approval": False,
                "plan_approved": True,
            },
            config={"configurable": {"thread_id": "test-thread-pause"}},
        )


@pytest.mark.asyncio
async def test_evidence_deduplication_collapses_syndicated_copies() -> None:
    result = await run_evidence_deduplication(
        {
            "sources": [
                {
                    "source_id": "src_1",
                    "canonical_url": "https://wire.example.com/ai-report",
                    "content_hash": "hash_a",
                    "title": "AI Report",
                    "clean_text": "Global AI investment reached $95 billion in 2026 according to filings.",
                    "raw_excerpt": "Global AI investment reached $95 billion in 2026.",
                    "quality_score": 0.9,
                },
                {
                    "source_id": "src_2",
                    "canonical_url": "https://syndicate.example.net/repost-ai",
                    "content_hash": "hash_a",
                    "title": "AI Report Syndicated",
                    "clean_text": "Global AI investment reached $95 billion in 2026 according to filings.",
                    "raw_excerpt": "Global AI investment reached $95 billion in 2026.",
                    "quality_score": 0.6,
                },
            ]
        },
        runtime=ProviderRuntimeConfig(),
    )
    flagged = [s for s in result["sources"] if s["is_duplicate"]]
    assert len(flagged) == 1
    assert flagged[0]["duplicate_of_id"] == "src_1"


@pytest.mark.asyncio
async def test_llm_rate_limit_error_surfaces_cleanly() -> None:
    from app.core.errors import ExternalServiceError

    class RateLimitedRunnable:
        async def ainvoke(self, messages: list[Any]) -> dict[str, Any]:
            raise RuntimeError("429 Too Many Requests: Rate limit exceeded")

    class RateLimitedChatModel:
        model_name = "gemini-2.5-flash"

        def with_structured_output(self, schema: type[BaseModel], include_raw: bool = True):
            return RateLimitedRunnable()

    graph = build_research_graph(
        runtime=ProviderRuntimeConfig(),
        search_provider=FakeSearchProvider(),
        checkpointer=MemorySaver(),
        llm_override=RateLimitedChatModel(),
        fetch_fn=fake_fetch,
    )
    with pytest.raises(ExternalServiceError, match="LLM call failed"):
        await graph.ainvoke(
            {
                "session_id": "sess-rate-limit",
                "user_id": "user-1",
                "question": "Analyze AI automation impact",
                "depth": "quick",
                "max_sources": 4,
                "require_plan_approval": False,
                "plan_approved": True,
            },
            config={"configurable": {"thread_id": "test-thread-rl"}},
        )
