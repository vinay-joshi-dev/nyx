"""Research session, plan, task, execution, source, and claim schemas."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ResearchDepth = Literal["quick", "standard", "deep"]
ReportLanguage = Literal["en", "hi"]
SessionStatus = Literal[
    "draft",
    "queued",
    "running",
    "paused",
    "awaiting_approval",
    "completed",
    "failed",
    "cancelled",
]


class SourcePreferencesInput(BaseModel):
    preferred_domains: list[str] = Field(default_factory=list)
    excluded_domains: list[str] = Field(default_factory=list)
    source_types: list[str] = Field(default_factory=list)


class ResearchCreateRequest(BaseModel):
    question: str = Field(min_length=10, max_length=4000)
    title: str | None = Field(default=None, max_length=240)
    depth: ResearchDepth = "standard"
    report_language: ReportLanguage = "en"
    max_sources: int = Field(default=12, ge=3, le=50)
    date_range_start: datetime | None = None
    date_range_end: datetime | None = None
    source_preferences: SourcePreferencesInput = Field(default_factory=SourcePreferencesInput)
    instructions: str | None = Field(default=None, max_length=4000)
    require_plan_approval: bool = False
    auto_start: bool = True


class ResearchResumeRequest(BaseModel):
    approve_plan: bool = True
    plan_notes: str | None = Field(default=None, max_length=2000)


class ResearchPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    objectives: list[str]
    subtopics: list[str]
    research_questions: list[str]
    search_strategy: dict[str, Any]
    evidence_requirements: list[str]
    approved: bool
    approved_at: datetime | None = None


class ResearchTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_type: str
    query_text: str
    subtopic: str | None = None
    status: str
    result_count: int
    error_message: str | None = None
    created_at: datetime


class AgentExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_name: str
    agent_name: str
    status: str
    attempt: int
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    tokens_input: int
    tokens_output: int
    duration_ms: int
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_id: uuid.UUID
    snippet: str
    context_heading: str | None = None
    relevance_score: float
    created_at: datetime


class ResearchSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    url: str
    canonical_url: str
    domain: str
    title: str
    author: str | None = None
    published_at: datetime | None = None
    source_type: str
    raw_excerpt: str
    is_duplicate: bool
    duplicate_of_id: uuid.UUID | None = None
    quality_score: float
    quality_factors: dict[str, Any]
    quality_limitations: str
    robots_allowed: bool
    retrieval_status: str
    created_at: datetime
    evidences: list[EvidenceOut] = Field(default_factory=list)


class ClaimSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_id: uuid.UUID
    evidence_id: uuid.UUID | None = None
    stance: str
    excerpt: str


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    claim_code: str
    claim_text: str
    verification_status: str
    confidence: float
    confidence_rationale: str
    published_at: datetime | None = None
    conflict_details: dict[str, Any]
    claim_sources: list[ClaimSourceOut] = Field(default_factory=list)


class ResearchSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    question: str
    depth: str
    report_language: str = "en"
    max_sources: int
    date_range_start: datetime | None = None
    date_range_end: datetime | None = None
    source_preferences: dict[str, Any]
    instructions: str | None = None
    require_plan_approval: bool
    status: str
    current_node: str | None = None
    error_message: str | None = None
    token_usage: dict[str, Any]
    estimated_cost_usd: float
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    report_id: uuid.UUID | None = None


class ResearchSessionDetailOut(ResearchSessionOut):
    plan: ResearchPlanOut | None = None
    tasks: list[ResearchTaskOut] = Field(default_factory=list)
    executions: list[AgentExecutionOut] = Field(default_factory=list)
    sources: list[ResearchSourceOut] = Field(default_factory=list)
    claims: list[ClaimOut] = Field(default_factory=list)


class ResearchSessionListOut(BaseModel):
    items: list[ResearchSessionOut]
    total: int
    limit: int
    offset: int


class ResearchEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    sequence: int
    event_type: str
    node_name: str | None = None
    payload: dict[str, Any]
    created_at: datetime
