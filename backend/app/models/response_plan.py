"""ResponsePlan ORM model with approval consistency checks and RESTRICT FKs (T004)."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ResponsePlan(Base):
    """Drafted customer response plan requiring human approval before sending."""

    __tablename__ = "response_plans"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'ready_to_send', 'rejected')", name="status"),
        CheckConstraint(
            "(status = 'draft' AND decided_at IS NULL AND reviewed_by IS NULL) OR "
            "(status IN ('ready_to_send', 'rejected') "
            "AND decided_at IS NOT NULL AND reviewed_by IS NOT NULL)",
            name="decision_consistency",
        ),
        Index("ix_response_plans_status_created_at", "status", "created_at"),
        Index("ix_response_plans_complaint_id", "complaint_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    complaint_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("complaints.complaint_id", ondelete="RESTRICT"),
        nullable=False,
    )
    agent_run_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("agent_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    plan_summary: Mapped[str] = mapped_column(Text, nullable=False)
    draft_reply: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'draft'")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
