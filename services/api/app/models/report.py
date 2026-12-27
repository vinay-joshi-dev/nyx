"""Research report, structured sections, and saved bookmarks models."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PortableJSON, PortableUUID, TimestampMixin


class ResearchReport(TimestampMixin, Base):
    __tablename__ = "research_reports"

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    methodology: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    conclusions: Mapped[str] = mapped_column(Text, nullable=False)
    charts_data: Mapped[list] = mapped_column(PortableJSON(), default=list, nullable=False)
    citation_validation_summary: Mapped[dict] = mapped_column(
        PortableJSON(), default=dict, nullable=False
    )
    translated_versions: Mapped[dict] = mapped_column(
        PortableJSON(), default=dict, nullable=False
    )
    share_token: Mapped[str | None] = mapped_column(String(96), unique=True, index=True, nullable=True)
    is_shared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    markdown_content: Mapped[str] = mapped_column(Text, default="", nullable=False)

    sections: Mapped[list["ReportSection"]] = relationship(
        back_populates="report",
        order_by="ReportSection.order_index",
        cascade="all, delete-orphan",
    )


class ReportSection(TimestampMixin, Base):
    __tablename__ = "report_sections"

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    section_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list] = mapped_column(PortableJSON(), default=list, nullable=False)

    report: Mapped["ResearchReport"] = relationship(back_populates="sections")


class SavedReport(TimestampMixin, Base):
    __tablename__ = "saved_reports"
    __table_args__ = (UniqueConstraint("user_id", "report_id", name="uq_saved_user_report"),)

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
