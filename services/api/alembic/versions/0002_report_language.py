"""Add English/Hindi report language and cached translations.

Revision ID: 0002_report_language
Revises: 0001_initial_schema
Create Date: 2026-12-27 06:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.db.base import PortableJSON

revision: str = "0002_report_language"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_settings",
        sa.Column("default_report_language", sa.String(8), nullable=False, server_default="en"),
    )
    op.add_column(
        "research_sessions",
        sa.Column("report_language", sa.String(8), nullable=False, server_default="en"),
    )
    op.add_column(
        "research_reports",
        sa.Column("language", sa.String(8), nullable=False, server_default="en"),
    )
    op.add_column(
        "research_reports",
        sa.Column("translated_versions", PortableJSON(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("research_reports", "translated_versions")
    op.drop_column("research_reports", "language")
    op.drop_column("research_sessions", "report_language")
    op.drop_column("user_settings", "default_report_language")
