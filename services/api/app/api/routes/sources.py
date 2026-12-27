"""Sources explorer routes with filtering and provenance details."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.evidence import Claim, ClaimSource
from app.models.report import ResearchReport
from app.models.user import User
from app.repositories.research_repo import ResearchRepository
from app.schemas.reports import SourceDetailOut, SourceListOut
from app.schemas.research import ClaimOut, ResearchSourceOut

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get("", response_model=SourceListOut)
async def list_sources(
    q: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    source_type: str | None = Query(default=None),
    min_quality: float | None = Query(default=None, ge=0.0, le=1.0),
    session_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceListOut:
    items, total = await ResearchRepository(db).list_user_sources(
        current_user.id,
        q=q,
        domain=domain,
        source_type=source_type,
        min_quality=min_quality,
        session_id=session_id,
        limit=limit,
        offset=offset,
    )
    return SourceListOut(
        items=[ResearchSourceOut.model_validate(s) for s in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{source_id}", response_model=SourceDetailOut)
async def get_source(
    source_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceDetailOut:
    repo = ResearchRepository(db)
    source = await repo.get_user_source(source_id, current_user.id)
    if not source:
        raise NotFoundError("Source not found")

    reports = list(
        (
            await db.scalars(
                select(ResearchReport).where(
                    ResearchReport.session_id == source.session_id,
                    ResearchReport.user_id == current_user.id,
                )
            )
        ).all()
    )
    claim_ids = list(
        (
            await db.scalars(
                select(ClaimSource.claim_id).where(ClaimSource.source_id == source.id)
            )
        ).all()
    )
    claims: list[Claim] = []
    if claim_ids:
        claims = list((await db.scalars(select(Claim).where(Claim.id.in_(claim_ids)))).all())

    base = ResearchSourceOut.model_validate(source).model_dump()
    return SourceDetailOut(
        **base,
        associated_reports=[{"id": str(r.id), "title": r.title} for r in reports],
        associated_claims=[ClaimOut.model_validate(c) for c in claims],
    )
