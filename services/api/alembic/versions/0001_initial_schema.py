"""Initial Nyx relational schema.

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-12-27 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.db.base import PortableJSON, PortableUUID

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("role", sa.String(32), nullable=False, server_default="analyst"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "workspaces",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("owner_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("slug", sa.String(180), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workspaces_owner_id", "workspaces", ["owner_id"])
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"], unique=True)

    op.create_table(
        "user_settings",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("default_depth", sa.String(24), nullable=False, server_default="standard"),
        sa.Column("default_max_sources", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("default_provider", sa.String(48), nullable=False, server_default="google_gemini"),
        sa.Column("planning_model", sa.String(120), nullable=False),
        sa.Column("query_model", sa.String(120), nullable=False),
        sa.Column("extraction_model", sa.String(120), nullable=False),
        sa.Column("verification_model", sa.String(120), nullable=False),
        sa.Column("synthesis_model", sa.String(120), nullable=False),
        sa.Column("data_retention_days", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("allow_langsmith_tracing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "api_key_references",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(48), nullable=False),
        sa.Column("label", sa.String(80), nullable=False, server_default="default"),
        sa.Column("encrypted_key", sa.Text(), nullable=False),
        sa.Column("key_fingerprint", sa.String(24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "provider", "label", name="uq_user_provider_label"),
    )
    op.create_index("ix_api_key_references_user_id", "api_key_references", ["user_id"])

    op.create_table(
        "revoked_tokens",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("jti", sa.String(64), nullable=False, unique=True),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)

    op.create_table(
        "research_sessions",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("workspace_id", PortableUUID(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("depth", sa.String(24), nullable=False, server_default="standard"),
        sa.Column("max_sources", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("date_range_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("date_range_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_preferences", PortableJSON(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("require_plan_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("current_node", sa.String(64), nullable=True),
        sa.Column("langgraph_thread_id", sa.String(120), nullable=False, unique=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("token_usage", PortableJSON(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Numeric(10, 6), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_research_sessions_user_id", "research_sessions", ["user_id"])
    op.create_index("ix_research_sessions_status", "research_sessions", ["status"])

    op.create_table(
        "research_plans",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("objectives", PortableJSON(), nullable=False),
        sa.Column("subtopics", PortableJSON(), nullable=False),
        sa.Column("research_questions", PortableJSON(), nullable=False),
        sa.Column("search_strategy", PortableJSON(), nullable=False),
        sa.Column("evidence_requirements", PortableJSON(), nullable=False),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "research_tasks",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_type", sa.String(48), nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("subtopic", sa.String(200), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("result_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_research_tasks_session_id", "research_tasks", ["session_id"])

    op.create_table(
        "agent_executions",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_name", sa.String(64), nullable=False),
        sa.Column("agent_name", sa.String(80), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="started"),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("input_summary", PortableJSON(), nullable=False),
        sa.Column("output_summary", PortableJSON(), nullable=False),
        sa.Column("tokens_input", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_output", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_executions_session_id", "agent_executions", ["session_id"])

    op.create_table(
        "research_events",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("node_name", sa.String(64), nullable=True),
        sa.Column("payload", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_research_events_session_seq", "research_events", ["session_id", "sequence"])

    op.create_table(
        "research_sources",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("canonical_url", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("author", sa.String(240), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_type", sa.String(32), nullable=False, server_default="unknown"),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_excerpt", sa.Text(), nullable=False),
        sa.Column("clean_text", sa.Text(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("duplicate_of_id", PortableUUID(), sa.ForeignKey("research_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("quality_factors", PortableJSON(), nullable=False),
        sa.Column("quality_limitations", sa.Text(), nullable=False),
        sa.Column("robots_allowed", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("retrieval_status", sa.String(32), nullable=False, server_default="extracted"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_research_sources_session_id", "research_sources", ["session_id"])
    op.create_index("ix_research_sources_user_id", "research_sources", ["user_id"])
    op.create_index("ix_research_sources_domain", "research_sources", ["domain"])

    op.create_table(
        "evidences",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", PortableUUID(), sa.ForeignKey("research_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("context_heading", sa.String(240), nullable=True),
        sa.Column("relevance_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("embedding", PortableJSON(), nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evidences_session_id", "evidences", ["session_id"])
    op.create_index("ix_evidences_source_id", "evidences", ["source_id"])

    op.create_table(
        "claims",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("claim_code", sa.String(32), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="unverified"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confidence_rationale", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("conflict_details", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_claims_session_id", "claims", ["session_id"])

    op.create_table(
        "claim_sources",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("claim_id", PortableUUID(), sa.ForeignKey("claims.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", PortableUUID(), sa.ForeignKey("research_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_id", PortableUUID(), sa.ForeignKey("evidences.id", ondelete="SET NULL"), nullable=True),
        sa.Column("stance", sa.String(32), nullable=False, server_default="supports"),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_claim_sources_claim_id", "claim_sources", ["claim_id"])

    op.create_table(
        "research_reports",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("session_id", PortableUUID(), sa.ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=False),
        sa.Column("methodology", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("conclusions", sa.Text(), nullable=False),
        sa.Column("charts_data", PortableJSON(), nullable=False),
        sa.Column("citation_validation_summary", PortableJSON(), nullable=False),
        sa.Column("share_token", sa.String(96), nullable=True, unique=True),
        sa.Column("is_shared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("markdown_content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_research_reports_user_id", "research_reports", ["user_id"])

    op.create_table(
        "report_sections",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("report_id", PortableUUID(), sa.ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section_key", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("citations", PortableJSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_report_sections_report_id", "report_sections", ["report_id"])

    op.create_table(
        "saved_reports",
        sa.Column("id", PortableUUID(), primary_key=True),
        sa.Column("user_id", PortableUUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("report_id", PortableUUID(), sa.ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "report_id", name="uq_saved_user_report"),
    )
    op.create_index("ix_saved_reports_user_id", "saved_reports", ["user_id"])


def downgrade() -> None:
    op.drop_table("saved_reports")
    op.drop_table("report_sections")
    op.drop_table("research_reports")
    op.drop_table("claim_sources")
    op.drop_table("claims")
    op.drop_table("evidences")
    op.drop_table("research_sources")
    op.drop_table("research_events")
    op.drop_table("agent_executions")
    op.drop_table("research_tasks")
    op.drop_table("research_plans")
    op.drop_table("research_sessions")
    op.drop_table("revoked_tokens")
    op.drop_table("api_key_references")
    op.drop_table("user_settings")
    op.drop_table("workspaces")
    op.drop_table("users")
