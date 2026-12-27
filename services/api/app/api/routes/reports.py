"""Research reports, bookmarks, controlled sharing, and Markdown/PDF exports."""

import secrets
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_user
from app.core.errors import AuthenticationError, NotFoundError, ValidationError
from app.db.session import get_db
from app.models.report import SavedReport
from app.models.user import User
from app.repositories.research_repo import ResearchRepository
from app.schemas.reports import (
    ReportListOut,
    ReportSectionOut,
    ResearchReportDetailOut,
    ResearchReportSummaryOut,
    ShareToggleRequest,
    TranslateReportRequest,
)
from app.schemas.research import ClaimOut, ResearchSourceOut
from app.services.export_service import render_report_markdown, render_report_pdf
from app.services.research_runner import _load_runtime_config
from app.services.translation_service import get_localized_report_view, translate_report_payload

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("", response_model=ReportListOut)
async def list_reports(
    saved_only: bool = Query(default=False),
    q: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReportListOut:
    rows, total = await ResearchRepository(db).list_reports(
        current_user.id, saved_only=saved_only, q=q, limit=limit, offset=offset
    )
    items = []
    for report, is_saved in rows:
        data = ResearchReportSummaryOut.model_validate(report).model_dump()
        data["is_saved"] = is_saved
        items.append(ResearchReportSummaryOut(**data))
    return ReportListOut(items=items, total=total, limit=limit, offset=offset)


def _build_report_detail(
    report,
    *,
    requested_lang: str | None,
    current_user: User | None,
    is_saved: bool,
    sources: list,
    claims: list,
) -> ResearchReportDetailOut:
    view = get_localized_report_view(report, requested_lang)
    available = [report.language] + [
        code for code in (report.translated_versions or {}).keys() if code != report.language
    ]
    return ResearchReportDetailOut(
        id=report.id,
        session_id=report.session_id,
        title=view["title"],
        language=report.language,
        active_language=view["active_language"],
        available_languages=available,
        executive_summary=view["executive_summary"],
        methodology=view["methodology"],
        limitations=view["limitations"],
        conclusions=view["conclusions"],
        charts_data=report.charts_data,
        citation_validation_summary=report.citation_validation_summary,
        share_token=report.share_token if current_user and current_user.id == report.user_id else None,
        is_shared=report.is_shared,
        is_saved=is_saved,
        markdown_content=view["markdown_content"],
        created_at=report.created_at,
        updated_at=report.updated_at,
        sections=[
            ReportSectionOut(
                id=s["id"],
                section_key=s["section_key"],
                title=s["title"],
                order_index=s["order_index"],
                content_markdown=s["content_markdown"],
                citations=s.get("citations", []),
            )
            for s in view["sections"]
        ],
        sources=[ResearchSourceOut.model_validate(s) for s in sources],
        claims=[ClaimOut.model_validate(c) for c in claims],
    )


@router.get("/{report_id}", response_model=ResearchReportDetailOut)
async def get_report(
    report_id: uuid.UUID,
    share_token: str | None = Query(default=None),
    lang: str | None = Query(default=None, pattern="^(en|hi)$"),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchReportDetailOut:
    if current_user is None and not share_token:
        raise AuthenticationError("Authentication or valid share token required")

    repo = ResearchRepository(db)
    report = await repo.get_report(
        report_id,
        user_id=current_user.id if current_user else None,
        share_token=share_token,
    )
    if not report:
        raise NotFoundError("Research report not found")

    is_saved = False
    if current_user:
        saved = await db.scalar(
            select(SavedReport.id).where(
                SavedReport.user_id == current_user.id,
                SavedReport.report_id == report.id,
            )
        )
        is_saved = saved is not None

    sources = await repo.list_sources_for_session(report.session_id)
    claims = await repo.list_claims_for_session(report.session_id)
    return _build_report_detail(
        report,
        requested_lang=lang,
        current_user=current_user,
        is_saved=is_saved,
        sources=sources,
        claims=claims,
    )


@router.post("/{report_id}/translate", response_model=ResearchReportDetailOut)
async def translate_report(
    report_id: uuid.UUID,
    payload: TranslateReportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchReportDetailOut:
    repo = ResearchRepository(db)
    report = await repo.get_report(report_id, user_id=current_user.id)
    if not report:
        raise NotFoundError("Research report not found")

    target = payload.target_language
    cached = dict(report.translated_versions or {})
    if target != report.language and target not in cached:
        runtime = await _load_runtime_config(db, current_user.id)
        translated = await translate_report_payload(
            report,
            target_language=target,
            runtime=runtime,
        )
        cached[target] = translated
        report.translated_versions = cached
        await db.commit()
        await db.refresh(report)

    saved = await db.scalar(
        select(SavedReport.id).where(
            SavedReport.user_id == current_user.id,
            SavedReport.report_id == report.id,
        )
    )
    sources = await repo.list_sources_for_session(report.session_id)
    claims = await repo.list_claims_for_session(report.session_id)
    return _build_report_detail(
        report,
        requested_lang=target,
        current_user=current_user,
        is_saved=saved is not None,
        sources=sources,
        claims=claims,
    )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    report = await ResearchRepository(db).get_report(report_id, user_id=current_user.id)
    if not report:
        raise NotFoundError("Research report not found")
    await db.delete(report)
    await db.commit()


@router.post("/{report_id}/save")
async def save_report(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    report = await ResearchRepository(db).get_report(report_id, user_id=current_user.id)
    if not report:
        raise NotFoundError("Research report not found")
    existing = await db.scalar(
        select(SavedReport).where(
            SavedReport.user_id == current_user.id,
            SavedReport.report_id == report.id,
        )
    )
    if not existing:
        db.add(SavedReport(user_id=current_user.id, report_id=report.id))
        await db.commit()
    return {"saved": True}


@router.delete("/{report_id}/save")
async def unsave_report(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    existing = await db.scalar(
        select(SavedReport).where(
            SavedReport.user_id == current_user.id,
            SavedReport.report_id == report_id,
        )
    )
    if existing:
        await db.delete(existing)
        await db.commit()
    return {"saved": False}


@router.post("/{report_id}/share")
async def toggle_share(
    report_id: uuid.UUID,
    payload: ShareToggleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | bool | None]:
    report = await ResearchRepository(db).get_report(report_id, user_id=current_user.id)
    if not report:
        raise NotFoundError("Research report not found")
    report.is_shared = payload.is_shared
    if payload.is_shared and not report.share_token:
        report.share_token = secrets.token_urlsafe(24)
    elif not payload.is_shared:
        report.share_token = None
    await db.commit()
    return {"is_shared": report.is_shared, "share_token": report.share_token}


@router.get("/{report_id}/export")
async def export_report(
    report_id: uuid.UUID,
    export_format: str = Query(default="markdown", alias="format"),
    lang: str | None = Query(default=None, pattern="^(en|hi)$"),
    share_token: str | None = Query(default=None),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if current_user is None and not share_token:
        raise AuthenticationError("Authentication or share token required")

    report = await ResearchRepository(db).get_report(
        report_id,
        user_id=current_user.id if current_user else None,
        share_token=share_token,
    )
    if not report:
        raise NotFoundError("Research report not found")

    safe_slug = "".join(ch if ch.isalnum() else "-" for ch in report.title[:48]).strip("-").lower() or "nyx-report"
    fmt = export_format.lower()
    if fmt == "markdown":
        content = render_report_markdown(report, lang=lang)
        return Response(
            content=content,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}.md"'},
        )
    if fmt == "pdf":
        pdf_bytes = render_report_pdf(report, lang=lang)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}.pdf"'},
        )
    raise ValidationError("Export format must be 'markdown' or 'pdf'")
