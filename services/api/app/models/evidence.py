"""Research source, evidence snippet, claim, and claim-source link models."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PortableJSON, PortableUUID, TimestampMixin


class ResearchSource(TimestampMixin, Base):
    __tablename__ = "research_sources"

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_url: Mapped[str] = mapped_column(Text, index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    author: Mapped[str | None] = mapped_column(String(240), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="unknown", index=True, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    raw_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    clean_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_of_id: Mapped[uuid.UUID | None] = mapped_column(
        PortableUUID(), ForeignKey("research_sources.id", ondelete="SET NULL"), nullable=True
    )
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    quality_factors: Mapped[dict] = mapped_column(PortableJSON(), default=dict, nullable=False)
    quality_limitations: Mapped[str] = mapped_column(Text, default="", nullable=False)
    robots_allowed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    retrieval_status: Mapped[str] = mapped_column(String(32), default="extracted", nullable=False)

    evidences: Mapped[list["Evidence"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )


class Evidence(TimestampMixin, Base):
    __tablename__ = "evidences"

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_sources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    snippet: Mapped[str] = mapped_column(Text, nullable=False)
    context_heading: Mapped[str | None] = mapped_column(String(240), nullable=True)
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(PortableJSON(), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    source: Mapped["ResearchSource"] = relationship(back_populates="evidences")


class Claim(TimestampMixin, Base):
    __tablename__ = "claims"

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    claim_code: Mapped[str] = mapped_column(String(32), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", index=True, nullable=False
    )
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    conflict_details: Mapped[dict] = mapped_column(PortableJSON(), default=dict, nullable=False)

    claim_sources: Mapped[list["ClaimSource"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )


class ClaimSource(TimestampMixin, Base):
    __tablename__ = "claim_sources"

    id: Mapped[uuid.UUID] = mapped_column(PortableUUID(), primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(), ForeignKey("claims.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        PortableUUID(),
        ForeignKey("research_sources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        PortableUUID(), ForeignKey("evidences.id", ondelete="SET NULL"), nullable=True
    )
    stance: Mapped[str] = mapped_column(String(32), default="supports", nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)

    claim: Mapped["Claim"] = relationship(back_populates="claim_sources")
