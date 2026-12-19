import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    mode: Mapped[str] = mapped_column(String(24), default="PERSONAL", nullable=False)  # PERSONAL | TEAM
    year: Mapped[int] = mapped_column(Integer, default=2026, nullable=False)
    redacted_terms: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="EMPTY", nullable=False)  # EMPTY | PROCESSING | READY
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="workspaces")
    sources = relationship("Source", back_populates="workspace", cascade="all, delete-orphan")
    evidence_atoms = relationship("EvidenceAtom", back_populates="workspace", cascade="all, delete-orphan")
    monthly_telemetry = relationship("MonthlyTelemetry", back_populates="workspace", cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="workspace", cascade="all, delete-orphan")
    qa_messages = relationship("QAMessage", back_populates="workspace", cascade="all, delete-orphan")
    year_plans = relationship("YearPlan", back_populates="workspace", cascade="all, delete-orphan")
    stories = relationship("Story", back_populates="workspace", cascade="all, delete-orphan")
