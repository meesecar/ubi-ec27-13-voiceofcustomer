"""Safe, repeat-friendly PostgreSQL loader for complaints and quality_checks (T009)."""

from collections.abc import Sequence
from typing import Any

import pandas as pd
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Engine,
    Float,
    MetaData,
    String,
    Table,
    Text,
    func,
    inspect,
)
from sqlalchemy.dialects.postgresql import JSONB, insert

from quality import QualityCheckResult

_metadata = MetaData()

# Mirror only the columns the pipeline writes (leaving embedding untouched on upsert!).
complaints_table = Table(
    "complaints",
    _metadata,
    Column("complaint_id", String(64), primary_key=True),
    Column("date_received", Date, nullable=False),
    Column("product", String(128), nullable=False),
    Column("sub_product", String(128), nullable=True),
    Column("issue", String(255), nullable=False),
    Column("sub_issue", String(255), nullable=True),
    Column("narrative", Text, nullable=True),
    Column("company", String(255), nullable=True),
    Column("state", String(64), nullable=True),
    Column("zip_code", String(16), nullable=True),
    Column("submitted_via", String(64), nullable=True),
    Column("company_response", String(128), nullable=True),
    Column("timely_response", Boolean, nullable=True),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

quality_checks_table = Table(
    "quality_checks",
    _metadata,
    Column("run_id", String(64), nullable=False),
    Column("check_name", String(128), nullable=False),
    Column("passed", Boolean, nullable=False),
    Column("metric_value", Float(precision=53), nullable=True),
    Column("threshold", String(128), nullable=True),
    Column("details", JSONB, nullable=False),
)

MUTABLE_COLUMNS = (
    "date_received",
    "product",
    "sub_product",
    "issue",
    "sub_issue",
    "narrative",
    "company",
    "state",
    "zip_code",
    "submitted_via",
    "company_response",
    "timely_response",
)


class SchemaNotInitializedError(RuntimeError):
    """Raised when the database does not have the required 002-schema tables yet."""


def ensure_schema_ready(engine: Engine) -> None:
    """Fail loudly with a clear message if complaints or quality_checks is missing."""
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    missing = [name for name in ("complaints", "quality_checks") if name not in existing]
    if missing:
        raise SchemaNotInitializedError(
            f"Database schema is not initialized (missing {missing}). "
            "Run 'alembic upgrade head' first."
        )


def _none_if_na(value: Any) -> Any:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if pd.isna(value):
        return None
    return value


def save_quality_checks(engine: Engine, results: Sequence[QualityCheckResult]) -> int:
    """Persist all quality check outcomes for this run into quality_checks."""
    rows = [
        {
            "run_id": item.run_id,
            "check_name": item.check_name,
            "passed": bool(item.passed),
            "metric_value": float(item.metric_value),
            "threshold": item.threshold,
            "details": item.details,
        }
        for item in results
    ]
    if not rows:
        return 0
    with engine.begin() as conn:
        conn.execute(quality_checks_table.insert(), rows)
    return len(rows)


def upsert_complaints(
    engine: Engine,
    silver_df: pd.DataFrame,
    batch_size: int = 1000,
) -> int:
    """Insert new complaints or update existing ones on complaint_id (keeps embedding intact)."""
    if silver_df.empty:
        return 0

    records: list[dict[str, Any]] = []
    for row in silver_df.to_dict(orient="records"):
        record = {col: _none_if_na(row.get(col)) for col in ("complaint_id", *MUTABLE_COLUMNS)}
        records.append(record)

    base_stmt = insert(complaints_table)
    # Explicitly update only mutable columns + updated_at so embedding & ingested_at stay safe.
    update_cols = {col: getattr(base_stmt.excluded, col) for col in MUTABLE_COLUMNS}
    update_cols["updated_at"] = func.now()
    upsert_stmt = base_stmt.on_conflict_do_update(
        index_elements=["complaint_id"],
        set_=update_cols,
    )

    with engine.begin() as conn:
        for start in range(0, len(records), batch_size):
            batch = records[start : start + batch_size]
            conn.execute(upsert_stmt, batch)

    return len(records)
