"""Research session orchestration routes and SSE event stream."""

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Header, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.db.session import get_db
from app.models.research import ResearchSession
from app.models.user import User
from app.repositories.research_repo import ResearchRepository
from app.repositories.user_repo import UserRepository
from app.schemas.research import (
    ClaimOut,
    ResearchCreateRequest,
    ResearchPlanOut,
    ResearchResumeRequest,
    ResearchSessionDetailOut,
    ResearchSessionListOut,
    ResearchSessionOut,
    ResearchSourceOut,
)
from app.services.event_bus import broker

router = APIRouter(prefix="/api/research", tags=["research"])


def _to_session_out(session: ResearchSession, report_id: uuid.UUID | None) -> ResearchSessionOut:
    data = ResearchSessionOut.model_validate(session).model_dump()
    data["report_id"] = report_id
    return ResearchSessionOut(**data)


@router.post("", response_model=ResearchSessionOut, status_code=status.HTTP_201_CREATED)
async def create_research(
    payload: ResearchCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionOut:
    workspace = await UserRepository(db).get_primary_workspace(current_user.id)
    if not workspace:
        raise ValidationError("User workspace not initialized")

    session_id = uuid.uuid4()
    title = (payload.title or payload.question.strip().splitlines()[0])[:240]
    session = ResearchSession(
        id=session_id,
        workspace_id=workspace.id,
        user_id=current_user.id,
        title=title,
        question=payload.question.strip(),
        depth=payload.depth,
        report_language=payload.report_language,
        max_sources=payload.max_sources,
        date_range_start=payload.date_range_start,
        date_range_end=payload.date_range_end,
        source_preferences=payload.source_preferences.model_dump(),
        instructions=payload.instructions,
        require_plan_approval=payload.require_plan_approval,
        status="queued" if payload.auto_start else "draft",
        langgraph_thread_id=f"nyx-thread-{session_id}",
    )
    repo = ResearchRepository(db)
    await repo.create_session(session)
    await repo.append_event(
        session.id,
        "session_status",
        None,
        {"status": session.status, "title": session.title},
    )
    await db.commit()

    if payload.auto_start:
        await broker.enqueue_job({"session_id": str(session.id), "resume": False})

    return _to_session_out(session, None)


@router.get("", response_model=ResearchSessionListOut)
async def list_research(
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionListOut:
    repo = ResearchRepository(db)
    sessions, total = await repo.list_sessions(
        current_user.id, status=status_filter, q=q, limit=limit, offset=offset
    )
    items = []
    for s in sessions:
        rid = await repo.get_report_id_for_session(s.id)
        items.append(_to_session_out(s, rid))
    return ResearchSessionListOut(items=items, total=total, limit=limit, offset=offset)


@router.get("/{session_id}", response_model=ResearchSessionDetailOut)
async def get_research(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionDetailOut:
    repo = ResearchRepository(db)
    session = await repo.get_session_detail(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")

    report_id = await repo.get_report_id_for_session(session.id)
    sources = await repo.list_sources_for_session(session.id)
    claims = await repo.list_claims_for_session(session.id)
    base = _to_session_out(session, report_id).model_dump()
    return ResearchSessionDetailOut(
        **base,
        plan=ResearchPlanOut.model_validate(session.plan) if session.plan else None,
        tasks=session.tasks,
        executions=session.executions,
        sources=[ResearchSourceOut.model_validate(s) for s in sources],
        claims=[ClaimOut.model_validate(c) for c in claims],
    )


@router.post("/{session_id}/start", response_model=ResearchSessionOut, status_code=status.HTTP_202_ACCEPTED)
async def start_research(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionOut:
    repo = ResearchRepository(db)
    session = await repo.get_session(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")
    if session.status in {"running", "queued"}:
        raise ConflictError("Research session is already active")

    session.status = "queued"
    session.error_message = None
    await db.commit()
    await broker.enqueue_job({"session_id": str(session.id), "resume": False})
    rid = await repo.get_report_id_for_session(session.id)
    return _to_session_out(session, rid)


@router.post("/{session_id}/pause", response_model=ResearchSessionOut)
async def pause_research(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionOut:
    repo = ResearchRepository(db)
    session = await repo.get_session(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")
    if session.status not in {"running", "queued"}:
        raise ConflictError(f"Cannot pause session in '{session.status}' state")

    session.status = "paused"
    await repo.append_event(session.id, "session_status", session.current_node, {"status": "paused"})
    await db.commit()
    rid = await repo.get_report_id_for_session(session.id)
    return _to_session_out(session, rid)


@router.post("/{session_id}/resume", response_model=ResearchSessionOut, status_code=status.HTTP_202_ACCEPTED)
async def resume_research(
    session_id: uuid.UUID,
    payload: ResearchResumeRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionOut:
    repo = ResearchRepository(db)
    session = await repo.get_session_detail(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")
    if session.status not in {"paused", "awaiting_approval", "failed"}:
        raise ConflictError(f"Cannot resume session in '{session.status}' state")

    approve = payload.approve_plan if payload else True
    if session.plan and approve:
        session.plan.approved = True
    if payload and payload.plan_notes:
        session.instructions = ((session.instructions or "") + "\n" + payload.plan_notes).strip()

    session.status = "queued"
    session.error_message = None
    await db.commit()
    await broker.enqueue_job(
        {"session_id": str(session.id), "resume": True, "approve_plan": approve}
    )
    rid = await repo.get_report_id_for_session(session.id)
    return _to_session_out(session, rid)


@router.post("/{session_id}/retry", response_model=ResearchSessionOut, status_code=status.HTTP_202_ACCEPTED)
async def retry_research(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionOut:
    repo = ResearchRepository(db)
    session = await repo.get_session(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")
    if session.status not in {"failed", "cancelled", "paused"}:
        raise ConflictError("Retry is only valid for failed, paused, or cancelled sessions")

    session.status = "queued"
    session.error_message = None
    await db.commit()
    await broker.enqueue_job({"session_id": str(session.id), "resume": True, "approve_plan": True})
    rid = await repo.get_report_id_for_session(session.id)
    return _to_session_out(session, rid)


@router.post("/{session_id}/cancel", response_model=ResearchSessionOut)
async def cancel_research(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionOut:
    repo = ResearchRepository(db)
    session = await repo.get_session(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")
    if session.status in {"completed", "cancelled"}:
        raise ConflictError(f"Session is already {session.status}")

    session.status = "cancelled"
    await repo.append_event(session.id, "session_status", session.current_node, {"status": "cancelled"})
    await db.commit()
    rid = await repo.get_report_id_for_session(session.id)
    return _to_session_out(session, rid)


@router.get("/{session_id}/events")
async def stream_research_events(
    session_id: uuid.UUID,
    after_sequence: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    repo = ResearchRepository(db)
    session = await repo.get_session(session_id, current_user.id)
    if not session:
        raise NotFoundError("Research session not found")

    start_seq = after_sequence
    if last_event_id and last_event_id.isdigit():
        start_seq = max(start_seq, int(last_event_id))

    history = await repo.list_events(session_id, after_sequence=start_seq)
    initial_status = session.status

    async def event_generator() -> AsyncGenerator[str, None]:
        last_sent = start_seq
        for ev in history:
            last_sent = max(last_sent, ev.sequence)
            payload = {
                "id": str(ev.id),
                "session_id": str(ev.session_id),
                "sequence": ev.sequence,
                "event_type": ev.event_type,
                "node_name": ev.node_name,
                "payload": ev.payload,
                "created_at": ev.created_at.isoformat(),
            }
            yield f"id: {ev.sequence}\nevent: {ev.event_type}\ndata: {json.dumps(payload)}\n\n"

        if initial_status in {"completed", "failed", "cancelled"}:
            return

        async for live_event in broker.subscribe(str(session_id)):
            seq = int(live_event.get("sequence", 0))
            if seq <= last_sent:
                continue
            last_sent = seq
            ev_type = live_event.get("event_type", "message")
            yield f"id: {seq}\nevent: {ev_type}\ndata: {json.dumps(live_event)}\n\n"
            if ev_type in {"session_status", "error"} and live_event.get("payload", {}).get("status") in {
                "completed",
                "failed",
                "cancelled",
                "paused",
                "awaiting_approval",
            }:
                await asyncio.sleep(0.05)
                break

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
