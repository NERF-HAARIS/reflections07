import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # JOURNAL | CALENDAR | CSV | LOG | RETRO
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    atom_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    workspace = relationship("Workspace", back_populates="sources")
    atoms = relationship("EvidenceAtom", back_populates="source", cascade="all, delete-orphan")


class EvidenceAtom(Base):
    __tablename__ = "evidence_atoms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ref_code: Mapped[str] = mapped_column(String(24), index=True, nullable=False)  # e.g., EV-001
    modality: Mapped[str] = mapped_column(String(32), nullable=False)  # NARRATIVE | CALENDAR_EVENT | QUANTITATIVE_ROW
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    month_key: Mapped[str] = mapped_column(String(16), index=True, nullable=False)  # e.g., 2026-08
    content: Mapped[str] = mapped_column(Text, nullable=False)
    numeric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    meta: Mapped[dict] = mapped_column("metadata", JSONB, default=dict, nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(768), nullable=True)

    workspace = relationship("Workspace", back_populates="evidence_atoms")
    source = relationship("Source", back_populates="atoms")


class MonthlyTelemetry(Base):
    __tablename__ = "monthly_telemetry"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    month_key: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    total_atoms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    narrative_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    meeting_hours: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    after_hours_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_spend: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    silence_gap_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_thin_evidence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    workspace = relationship("Workspace", back_populates="monthly_telemetry")
