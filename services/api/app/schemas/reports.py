"""Report, citation, source explorer, settings, and dashboard schemas."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.research import ClaimOut, ResearchSessionOut, ResearchSourceOut


class ReportSectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | str
    section_key: str
    title: str
    order_index: int
    content_markdown: str
    citations: list[dict[str, Any]]


class ResearchReportSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    title: str
    language: str = "en"
    executive_summary: str
    is_shared: bool
    is_saved: bool = False
    created_at: datetime
    updated_at: datetime


class ResearchReportDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    title: str
    language: str = "en"
    active_language: str = "en"
    available_languages: list[str] = Field(default_factory=lambda: ["en"])
    executive_summary: str
    methodology: str
    limitations: str
    conclusions: str
    charts_data: list[dict[str, Any]]
    citation_validation_summary: dict[str, Any]
    share_token: str | None = None
    is_shared: bool
    is_saved: bool = False
    markdown_content: str
    created_at: datetime
    updated_at: datetime
    sections: list[ReportSectionOut] = Field(default_factory=list)
    sources: list[ResearchSourceOut] = Field(default_factory=list)
    claims: list[ClaimOut] = Field(default_factory=list)


class ReportListOut(BaseModel):
    items: list[ResearchReportSummaryOut]
    total: int
    limit: int
    offset: int


class ShareToggleRequest(BaseModel):
    is_shared: bool


class TranslateReportRequest(BaseModel):
    target_language: str = Field(pattern="^(en|hi)$")


class SourceDetailOut(ResearchSourceOut):
    associated_reports: list[dict[str, Any]] = Field(default_factory=list)
    associated_claims: list[ClaimOut] = Field(default_factory=list)


class SourceListOut(BaseModel):
    items: list[ResearchSourceOut]
    total: int
    limit: int
    offset: int


class UserSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    default_depth: str
    default_report_language: str = "en"
    default_max_sources: int
    default_provider: str
    planning_model: str
    query_model: str
    extraction_model: str
    verification_model: str
    synthesis_model: str
    data_retention_days: int
    allow_langsmith_tracing: bool


class UserSettingsUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    default_depth: str | None = Field(default=None, pattern="^(quick|standard|deep)$")
    default_report_language: str | None = Field(default=None, pattern="^(en|hi)$")
    default_max_sources: int | None = Field(default=None, ge=3, le=50)
    default_provider: str | None = Field(
        default=None, pattern="^(google_gemini|openai|groq|openai_compatible)$"
    )
    planning_model: str | None = Field(default=None, min_length=2, max_length=120)
    query_model: str | None = Field(default=None, min_length=2, max_length=120)
    extraction_model: str | None = Field(default=None, min_length=2, max_length=120)
    verification_model: str | None = Field(default=None, min_length=2, max_length=120)
    synthesis_model: str | None = Field(default=None, min_length=2, max_length=120)
    data_retention_days: int | None = Field(default=None, ge=7, le=3650)
    allow_langsmith_tracing: bool | None = None


class APIKeyCreateRequest(BaseModel):
    provider: str = Field(pattern="^(google_gemini|openai|groq|tavily|openai_compatible)$")
    label: str = Field(default="default", min_length=1, max_length=80)
    api_key: str = Field(min_length=8, max_length=512)


class APIKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    label: str
    key_fingerprint: str
    is_active: bool
    last_used_at: datetime | None = None
    created_at: datetime


class SettingsOverviewOut(BaseModel):
    email: str
    full_name: str
    settings: UserSettingsOut
    api_keys: list[APIKeyOut]
    usage: dict[str, Any]


class DashboardOut(BaseModel):
    total_completed_reports: int
    research_in_progress: int
    saved_reports_count: int
    total_sources_collected: int
    recent_sessions: list[ResearchSessionOut]
    saved_reports: list[ResearchReportSummaryOut]
    recent_sources: list[ResearchSourceOut]
    usage: dict[str, Any]
