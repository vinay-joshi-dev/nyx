"""Typed LangGraph state and Pydantic structured output schemas for all 10 research agents."""

from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field


class ResearchPlanOutput(BaseModel):
    title: str = Field(description="Concise analytical title for the research brief")
    objectives: list[str] = Field(min_length=2, max_length=6)
    subtopics: list[str] = Field(min_length=2, max_length=8)
    research_questions: list[str] = Field(min_length=2, max_length=8)
    search_strategy: dict[str, Any] = Field(
        description="Search strategy specifying primary source targets, date focus, and verification approach"
    )
    evidence_requirements: list[str] = Field(min_length=2, max_length=6)


class QueryItemOutput(BaseModel):
    query: str = Field(min_length=4, max_length=220)
    subtopic: str
    rationale: str


class QueryGeneratorOutput(BaseModel):
    queries: list[QueryItemOutput] = Field(min_length=2, max_length=12)


class SourceQualityAssessmentOutput(BaseModel):
    source_id: str
    source_type: Literal["primary", "secondary", "news", "academic", "official", "unknown"]
    authority_score: float = Field(ge=0.0, le=1.0)
    relevance_score: float = Field(ge=0.0, le=1.0)
    recency_score: float = Field(ge=0.0, le=1.0)
    primary_evidence_score: float = Field(ge=0.0, le=1.0)
    corroboration_potential: float = Field(ge=0.0, le=1.0)
    content_quality_score: float = Field(ge=0.0, le=1.0)
    limitations: str = Field(
        description="Explicit caveats, potential biases, missing dates, or methodological limitations of this source"
    )


class BatchQualityOutput(BaseModel):
    assessments: list[SourceQualityAssessmentOutput]


class ExtractedClaimOutput(BaseModel):
    claim_text: str
    source_ids: list[str] = Field(min_length=1)
    evidence_snippets: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_rationale: str
    published_at: str | None = None


class ClaimExtractionOutput(BaseModel):
    claims: list[ExtractedClaimOutput] = Field(default_factory=list)


class ClaimVerificationItemOutput(BaseModel):
    claim_code: str
    verification_status: Literal["supported", "partially_supported", "contradicted", "unverified"]
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str
    supporting_source_ids: list[str] = Field(default_factory=list)
    contradicting_source_ids: list[str] = Field(default_factory=list)


class CrossVerificationOutput(BaseModel):
    results: list[ClaimVerificationItemOutput]


class ConflictItemOutput(BaseModel):
    topic: str
    statement_a: str
    source_ids_a: list[str]
    date_a: str | None = None
    statement_b: str
    source_ids_b: list[str]
    date_b: str | None = None
    possible_reasons: str


class ConflictDetectionOutput(BaseModel):
    conflicts: list[ConflictItemOutput] = Field(default_factory=list)


class ChartSeriesPoint(BaseModel):
    label: str
    value: float
    source_id: str | None = None


class ReportChartData(BaseModel):
    chart_id: str
    title: str
    unit: str
    chart_type: Literal["bar", "line"] = "bar"
    source_ids: list[str] = Field(default_factory=list)
    data: list[ChartSeriesPoint] = Field(default_factory=list)


class SynthesizedSectionOutput(BaseModel):
    section_key: str
    title: str
    content_markdown: str
    cited_source_ids: list[str] = Field(default_factory=list)


class ResearchSynthesisOutput(BaseModel):
    report_title: str
    executive_summary: str
    methodology: str
    key_findings_markdown: str
    detailed_analysis_markdown: str
    supporting_evidence_markdown: str
    contradictory_evidence_markdown: str
    important_statistics_markdown: str
    limitations: str
    conclusions: str
    charts: list[ReportChartData] = Field(default_factory=list)


class CitationJudgmentItem(BaseModel):
    citation_source_id: str
    claim_excerpt: str
    is_supported: bool
    reason: str


class CitationJudgmentOutput(BaseModel):
    judgments: list[CitationJudgmentItem] = Field(default_factory=list)


class TranslatedSectionOutput(BaseModel):
    section_key: str
    title: str
    content_markdown: str


class TranslatedReportOutput(BaseModel):
    title: str
    executive_summary: str
    methodology: str
    limitations: str
    conclusions: str
    sections: list[TranslatedSectionOutput]


class ResearchGraphState(TypedDict, total=False):
    session_id: str
    user_id: str
    question: str
    depth: str
    report_language: str
    max_sources: int
    date_range_start: str | None
    date_range_end: str | None
    source_preferences: dict[str, Any]
    instructions: str | None
    require_plan_approval: bool
    plan_approved: bool

    # Execution tracking
    current_node: str
    status: str
    error_message: str | None
    synthesis_attempts: int
    validation_feedback: str | None
    tokens_input: int
    tokens_output: int
    estimated_cost_usd: float

    # Agent outputs
    plan: dict[str, Any]
    queries: list[dict[str, Any]]
    search_results: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    evidences: list[dict[str, Any]]
    claims: list[dict[str, Any]]
    conflicts: list[dict[str, Any]]
    report_draft: dict[str, Any]
    citation_validation: dict[str, Any]
    final_report: dict[str, Any]
