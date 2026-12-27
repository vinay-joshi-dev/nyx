"""User settings, encrypted API key management, and dashboard summary routes."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError
from app.core.security import encrypt_secret, mask_secret
from app.db.session import get_db
from app.models.report import ResearchReport
from app.models.research import ResearchSession
from app.models.user import User
from app.repositories.research_repo import ResearchRepository
from app.repositories.user_repo import UserRepository
from app.schemas.reports import (
    APIKeyCreateRequest,
    APIKeyOut,
    DashboardOut,
    ResearchReportSummaryOut,
    SettingsOverviewOut,
    UserSettingsOut,
    UserSettingsUpdateRequest,
)
from app.schemas.research import ResearchSessionOut, ResearchSourceOut

router = APIRouter(tags=["settings-dashboard"])


async def _compute_usage(db: AsyncSession, user_id: uuid.UUID) -> dict:
    sessions = list(
        (await db.scalars(select(ResearchSession).where(ResearchSession.user_id == user_id))).all()
    )
    tokens_in = sum(int((s.token_usage or {}).get("tokens_input", 0)) for s in sessions)
    tokens_out = sum(int((s.token_usage or {}).get("tokens_output", 0)) for s in sessions)
    cost = sum(float(s.estimated_cost_usd or 0.0) for s in sessions)
    return {
        "total_sessions": len(sessions),
        "tokens_input": tokens_in,
        "tokens_output": tokens_out,
        "estimated_cost_usd": round(cost, 4),
    }


@router.get("/api/dashboard", response_model=DashboardOut)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardOut:
    repo = ResearchRepository(db)
    recent_sessions, _ = await repo.list_sessions(current_user.id, limit=8, offset=0)
    session_items = []
    for s in recent_sessions:
        rid = await repo.get_report_id_for_session(s.id)
        data = ResearchSessionOut.model_validate(s).model_dump()
        data["report_id"] = rid
        session_items.append(ResearchSessionOut(**data))

    total_reports = int(
        await db.scalar(
            select(func.count()).select_from(ResearchReport).where(ResearchReport.user_id == current_user.id)
        )
        or 0
    )
    in_progress = int(
        await db.scalar(
            select(func.count())
            .select_from(ResearchSession)
            .where(
                ResearchSession.user_id == current_user.id,
                ResearchSession.status.in_(["queued", "running", "awaiting_approval"]),
            )
        )
        or 0
    )
    saved_rows, saved_total = await repo.list_reports(current_user.id, saved_only=True, limit=6, offset=0)
    saved_reports = []
    for rep, is_saved in saved_rows:
        d = ResearchReportSummaryOut.model_validate(rep).model_dump()
        d["is_saved"] = is_saved
        saved_reports.append(ResearchReportSummaryOut(**d))

    sources, total_sources = await repo.list_user_sources(current_user.id, limit=6, offset=0)
    usage = await _compute_usage(db, current_user.id)

    return DashboardOut(
        total_completed_reports=total_reports,
        research_in_progress=in_progress,
        saved_reports_count=saved_total,
        total_sources_collected=total_sources,
        recent_sessions=session_items,
        saved_reports=saved_reports,
        recent_sources=[ResearchSourceOut.model_validate(s) for s in sources],
        usage=usage,
    )


@router.get("/api/settings", response_model=SettingsOverviewOut)
async def get_settings_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SettingsOverviewOut:
    user_repo = UserRepository(db)
    settings_row = await user_repo.get_settings(current_user.id)
    api_keys = await user_repo.list_api_keys(current_user.id)
    usage = await _compute_usage(db, current_user.id)
    return SettingsOverviewOut(
        email=current_user.email,
        full_name=current_user.full_name,
        settings=UserSettingsOut.model_validate(settings_row),
        api_keys=[APIKeyOut.model_validate(k) for k in api_keys],
        usage=usage,
    )


@router.put("/api/settings", response_model=SettingsOverviewOut)
async def update_settings(
    payload: UserSettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SettingsOverviewOut:
    user_repo = UserRepository(db)
    settings_row = await user_repo.get_settings(current_user.id)
    if not settings_row:
        raise NotFoundError("User settings not found")

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    for field in [
        "default_depth",
        "default_report_language",
        "default_max_sources",
        "default_provider",
        "planning_model",
        "query_model",
        "extraction_model",
        "verification_model",
        "synthesis_model",
        "data_retention_days",
        "allow_langsmith_tracing",
    ]:
        val = getattr(payload, field)
        if val is not None:
            setattr(settings_row, field, val)

    await db.commit()
    return await get_settings_overview(current_user, db)


@router.get("/api/settings/api-keys", response_model=list[APIKeyOut])
async def list_api_keys(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[APIKeyOut]:
    keys = await UserRepository(db).list_api_keys(current_user.id)
    return [APIKeyOut.model_validate(k) for k in keys]


@router.post("/api/settings/api-keys", response_model=APIKeyOut, status_code=status.HTTP_201_CREATED)
async def save_api_key(
    payload: APIKeyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIKeyOut:
    encrypted = encrypt_secret(payload.api_key.strip())
    fingerprint = mask_secret(payload.api_key)
    ref = await UserRepository(db).upsert_api_key(
        user_id=current_user.id,
        provider=payload.provider,
        label=payload.label.strip(),
        encrypted_key=encrypted,
        key_fingerprint=fingerprint,
    )
    await db.commit()
    return APIKeyOut.model_validate(ref)


@router.delete("/api/settings/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    key_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    repo = UserRepository(db)
    ref = await repo.get_api_key(current_user.id, key_id)
    if not ref:
        raise NotFoundError("API key not found")
    await db.delete(ref)
    await db.commit()
