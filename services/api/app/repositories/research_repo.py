"""Repository for research sessions, plans, tasks, executions, sources, claims, reports, and events."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.evidence import Claim, ResearchSource
from app.models.report import ResearchReport, SavedReport
from app.models.research import (
    ResearchEvent,
    ResearchPlan,
    ResearchSession,
)


class ResearchRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_session(self, session: ResearchSession) -> ResearchSession:
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_session(
        self, session_id: uuid.UUID, user_id: uuid.UUID | None = None
    ) -> ResearchSession | None:
        stmt = select(ResearchSession).where(ResearchSession.id == session_id)
        if user_id is not None:
            stmt = stmt.where(ResearchSession.user_id == user_id)
        return await self.db.scalar(stmt)

    async def get_session_detail(
        self, session_id: uuid.UUID, user_id: uuid.UUID
    ) -> ResearchSession | None:
        stmt = (
            select(ResearchSession)
            .where(ResearchSession.id == session_id, ResearchSession.user_id == user_id)
            .options(
                selectinload(ResearchSession.plan),
                selectinload(ResearchSession.tasks),
                selectinload(ResearchSession.executions),
            )
        )
        return await self.db.scalar(stmt)

    async def list_sessions(
        self,
        user_id: uuid.UUID,
        status: str | None = None,
        q: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ResearchSession], int]:
        base = select(ResearchSession).where(ResearchSession.user_id == user_id)
        count_stmt = select(func.count()).select_from(ResearchSession).where(
            ResearchSession.user_id == user_id
        )
        if status:
            base = base.where(ResearchSession.status == status)
            count_stmt = count_stmt.where(ResearchSession.status == status)
        if q:
            like = f"%{q.strip()}%"
            base = base.where(ResearchSession.title.ilike(like) | ResearchSession.question.ilike(like))
            count_stmt = count_stmt.where(
                ResearchSession.title.ilike(like) | ResearchSession.question.ilike(like)
            )

        total = int(await self.db.scalar(count_stmt) or 0)
        stmt = base.order_by(ResearchSession.created_at.desc()).limit(limit).offset(offset)
        rows = list((await self.db.scalars(stmt)).all())
        return rows, total

    async def get_report_id_for_session(self, session_id: uuid.UUID) -> uuid.UUID | None:
        stmt = select(ResearchReport.id).where(ResearchReport.session_id == session_id)
        return await self.db.scalar(stmt)

    async def list_sources_for_session(self, session_id: uuid.UUID) -> list[ResearchSource]:
        stmt = (
            select(ResearchSource)
            .where(ResearchSource.session_id == session_id)
            .options(selectinload(ResearchSource.evidences))
            .order_by(ResearchSource.quality_score.desc(), ResearchSource.created_at.asc())
        )
        return list((await self.db.scalars(stmt)).all())

    async def list_claims_for_session(self, session_id: uuid.UUID) -> list[Claim]:
        stmt = (
            select(Claim)
            .where(Claim.session_id == session_id)
            .options(selectinload(Claim.claim_sources))
            .order_by(Claim.claim_code.asc())
        )
        return list((await self.db.scalars(stmt)).all())

    async def next_event_sequence(self, session_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.max(ResearchEvent.sequence), 0)).where(
            ResearchEvent.session_id == session_id
        )
        current = int(await self.db.scalar(stmt) or 0)
        return current + 1

    async def append_event(
        self,
        session_id: uuid.UUID,
        event_type: str,
        node_name: str | None,
        payload: dict,
    ) -> ResearchEvent:
        seq = await self.next_event_sequence(session_id)
        event = ResearchEvent(
            session_id=session_id,
            sequence=seq,
            event_type=event_type,
            node_name=node_name,
            payload=payload,
            created_at=datetime.now(UTC),
        )
        self.db.add(event)
        await self.db.flush()
        return event

    async def list_events(
        self, session_id: uuid.UUID, after_sequence: int = 0
    ) -> list[ResearchEvent]:
        stmt = (
            select(ResearchEvent)
            .where(
                ResearchEvent.session_id == session_id,
                ResearchEvent.sequence > after_sequence,
            )
            .order_by(ResearchEvent.sequence.asc())
        )
        return list((await self.db.scalars(stmt)).all())

    async def upsert_plan(
        self,
        session_id: uuid.UUID,
        objectives: list[str],
        subtopics: list[str],
        research_questions: list[str],
        search_strategy: dict,
        evidence_requirements: list[str],
        approved: bool,
    ) -> ResearchPlan:
        existing = await self.db.scalar(
            select(ResearchPlan).where(ResearchPlan.session_id == session_id)
        )
        if existing:
            existing.objectives = objectives
            existing.subtopics = subtopics
            existing.research_questions = research_questions
            existing.search_strategy = search_strategy
            existing.evidence_requirements = evidence_requirements
            existing.approved = approved
            existing.approved_at = datetime.now(UTC) if approved else None
            await self.db.flush()
            return existing

        plan = ResearchPlan(
            session_id=session_id,
            objectives=objectives,
            subtopics=subtopics,
            research_questions=research_questions,
            search_strategy=search_strategy,
            evidence_requirements=evidence_requirements,
            approved=approved,
            approved_at=datetime.now(UTC) if approved else None,
        )
        self.db.add(plan)
        await self.db.flush()
        return plan

    async def get_report(
        self, report_id: uuid.UUID, user_id: uuid.UUID | None = None, share_token: str | None = None
    ) -> ResearchReport | None:
        stmt = (
            select(ResearchReport)
            .where(ResearchReport.id == report_id)
            .options(selectinload(ResearchReport.sections))
        )
        report = await self.db.scalar(stmt)
        if not report:
            return None
        if user_id is not None and report.user_id == user_id:
            return report
        if share_token and report.is_shared and report.share_token == share_token:
            return report
        return None

    async def list_reports(
        self,
        user_id: uuid.UUID,
        saved_only: bool = False,
        q: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[tuple[ResearchReport, bool]], int]:
        saved_ids_stmt = select(SavedReport.report_id).where(SavedReport.user_id == user_id)
        saved_ids = set((await self.db.scalars(saved_ids_stmt)).all())

        base = select(ResearchReport).where(ResearchReport.user_id == user_id)
        count_stmt = select(func.count()).select_from(ResearchReport).where(
            ResearchReport.user_id == user_id
        )
        if saved_only:
            if not saved_ids:
                return [], 0
            base = base.where(ResearchReport.id.in_(saved_ids))
            count_stmt = count_stmt.where(ResearchReport.id.in_(saved_ids))
        if q:
            like = f"%{q.strip()}%"
            base = base.where(
                ResearchReport.title.ilike(like) | ResearchReport.executive_summary.ilike(like)
            )
            count_stmt = count_stmt.where(
                ResearchReport.title.ilike(like) | ResearchReport.executive_summary.ilike(like)
            )

        total = int(await self.db.scalar(count_stmt) or 0)
        rows = list(
            (
                await self.db.scalars(
                    base.order_by(ResearchReport.created_at.desc()).limit(limit).offset(offset)
                )
            ).all()
        )
        return [(r, r.id in saved_ids) for r in rows], total

    async def list_user_sources(
        self,
        user_id: uuid.UUID,
        q: str | None = None,
        domain: str | None = None,
        source_type: str | None = None,
        min_quality: float | None = None,
        session_id: uuid.UUID | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[ResearchSource], int]:
        base = (
            select(ResearchSource)
            .where(ResearchSource.user_id == user_id)
            .options(selectinload(ResearchSource.evidences))
        )
        count_stmt = select(func.count()).select_from(ResearchSource).where(
            ResearchSource.user_id == user_id
        )

        if q:
            like = f"%{q.strip()}%"
            cond = ResearchSource.title.ilike(like) | ResearchSource.domain.ilike(like) | ResearchSource.raw_excerpt.ilike(like)
            base = base.where(cond)
            count_stmt = count_stmt.where(cond)
        if domain:
            base = base.where(ResearchSource.domain == domain.lower().strip())
            count_stmt = count_stmt.where(ResearchSource.domain == domain.lower().strip())
        if source_type:
            base = base.where(ResearchSource.source_type == source_type)
            count_stmt = count_stmt.where(ResearchSource.source_type == source_type)
        if min_quality is not None:
            base = base.where(ResearchSource.quality_score >= min_quality)
            count_stmt = count_stmt.where(ResearchSource.quality_score >= min_quality)
        if session_id is not None:
            base = base.where(ResearchSource.session_id == session_id)
            count_stmt = count_stmt.where(ResearchSource.session_id == session_id)

        total = int(await self.db.scalar(count_stmt) or 0)
        rows = list(
            (
                await self.db.scalars(
                    base.order_by(ResearchSource.created_at.desc()).limit(limit).offset(offset)
                )
            ).all()
        )
        return rows, total

    async def get_user_source(self, source_id: uuid.UUID, user_id: uuid.UUID) -> ResearchSource | None:
        stmt = (
            select(ResearchSource)
            .where(ResearchSource.id == source_id, ResearchSource.user_id == user_id)
            .options(selectinload(ResearchSource.evidences))
        )
        return await self.db.scalar(stmt)
