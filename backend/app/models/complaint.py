"""Complaint ORM model with CFPB natural primary key and optional embedding (T004)."""

from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Date, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Complaint(Base):
    """One public CFPB consumer financial complaint record."""

    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_product_date", "product", "date_received"),
        Index("ix_complaints_issue", "issue"),
        Index("ix_complaints_state", "state"),
        Index("ix_complaints_date_received", "date_received"),
        Index(
            "ix_complaints_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    complaint_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    date_received: Mapped[date] = mapped_column(Date, nullable=False)
    product: Mapped[str] = mapped_column(String(128), nullable=False)
    sub_product: Mapped[str | None] = mapped_column(String(128), nullable=True)
    issue: Mapped[str] = mapped_column(String(255), nullable=False)
    sub_issue: Mapped[str | None] = mapped_column(String(255), nullable=True)
    narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Nullable per Q2-C: lets pipeline load 100k+ complaints without embedding all of them.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(768), nullable=True)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # VARCHAR(64) accommodates full territory names such as UNITED STATES MINOR OUTLYING ISLANDS.
    state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    zip_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    submitted_via: Mapped[str | None] = mapped_column(String(64), nullable=True)
    company_response: Mapped[str | None] = mapped_column(String(128), nullable=True)
    timely_response: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
