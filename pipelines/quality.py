"""Five automated data quality checks for cleaned silver complaints (T005)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import pandas as pd

REQUIRED_FIELDS = ("complaint_id", "date_received", "product", "issue")
MIN_CFPB_DATE = date(2011, 1, 1)


@dataclass(frozen=True)
class QualityCheckResult:
    """One check outcome matching the quality_checks table in PostgreSQL."""

    run_id: str
    check_name: str
    passed: bool
    metric_value: float
    threshold: str
    details: dict[str, Any]


def all_checks_passed(results: Sequence[QualityCheckResult]) -> bool:
    """Strict gate helper: True only when every single quality check passed."""
    return bool(results) and all(item.passed for item in results)


def _check_required_fields(run_id: str, df: pd.DataFrame) -> QualityCheckResult:
    row_count = len(df)
    null_counts: dict[str, int] = {}
    for col in REQUIRED_FIELDS:
        if col not in df.columns:
            null_counts[col] = row_count if row_count > 0 else 1
            continue
        missing = 0
        for value in df[col]:
            if value is None or pd.isna(value):
                missing += 1
            elif isinstance(value, str) and not value.strip():
                missing += 1
        null_counts[col] = missing

    total_nulls = sum(null_counts.values())
    passed = row_count > 0 and total_nulls == 0
    return QualityCheckResult(
        run_id=run_id,
        check_name="non_null_required_fields",
        passed=passed,
        metric_value=float(total_nulls),
        threshold="row_count > 0 and 0 nulls",
        details={"row_count": row_count, "null_counts": null_counts},
    )


def _check_unique_ids(run_id: str, df: pd.DataFrame) -> QualityCheckResult:
    dup_count = int(df["complaint_id"].duplicated().sum()) if "complaint_id" in df.columns else 0
    return QualityCheckResult(
        run_id=run_id,
        check_name="unique_complaint_id",
        passed=dup_count == 0,
        metric_value=float(dup_count),
        threshold="0 duplicates",
        details={"duplicate_count": dup_count},
    )


def _check_product_allowlist(
    run_id: str, df: pd.DataFrame, allowed_products: Sequence[str]
) -> QualityCheckResult:
    allowed = {p.strip() for p in allowed_products if p.strip()}
    unexpected = []
    if "product" in df.columns:
        unexpected = sorted(
            {
                str(value)
                for value in df["product"]
                if value is not None and not pd.isna(value) and str(value) not in allowed
            }
        )
    bad_count = (
        int((~df["product"].isin(allowed)).sum()) if "product" in df.columns else 0
    )
    return QualityCheckResult(
        run_id=run_id,
        check_name="product_allowlist",
        passed=bad_count == 0,
        metric_value=float(bad_count),
        threshold="0 unexpected products",
        details={"unexpected_products": unexpected, "allowed_products": sorted(allowed)},
    )


def _check_dates(run_id: str, df: pd.DataFrame) -> QualityCheckResult:
    # +1 day buffer avoids false failures across UTC / local timezones.
    max_date = date.today() + timedelta(days=1)
    bad_count = 0
    if "date_received" in df.columns:
        for value in df["date_received"]:
            if value is None or pd.isna(value):
                bad_count += 1
                continue
            parsed = value if isinstance(value, date) else pd.to_datetime(value, errors="coerce")
            if parsed is None or pd.isna(parsed):
                bad_count += 1
                continue
            as_date = parsed.date() if hasattr(parsed, "date") and not isinstance(parsed, date) else parsed  # noqa: E501
            if as_date < MIN_CFPB_DATE or as_date > max_date:
                bad_count += 1
    return QualityCheckResult(
        run_id=run_id,
        check_name="valid_date_received",
        passed=bad_count == 0,
        metric_value=float(bad_count),
        threshold=f"0 dates outside {MIN_CFPB_DATE}..{max_date}",
        details={"invalid_date_count": bad_count},
    )


def _check_timely_domain(
    run_id: str, df: pd.DataFrame, raw_invalid_count: int
) -> QualityCheckResult:
    silver_invalid = 0
    if "timely_response" in df.columns:
        for value in df["timely_response"]:
            if value is None or pd.isna(value):
                continue
            if not isinstance(value, bool):
                silver_invalid += 1
    total_invalid = raw_invalid_count + silver_invalid
    return QualityCheckResult(
        run_id=run_id,
        check_name="timely_response_domain",
        passed=total_invalid == 0,
        metric_value=float(total_invalid),
        threshold="0 invalid timely_response values",
        details={
            "raw_invalid_count": raw_invalid_count,
            "silver_invalid_count": silver_invalid,
        },
    )


def run_quality_checks(
    silver_df: pd.DataFrame,
    allowed_products: Sequence[str],
    stats: Mapping[str, int] | None = None,
    run_id: str | None = None,
) -> tuple[str, list[QualityCheckResult]]:
    """Run all 5 data quality checks and return (run_id, results)."""
    active_run_id = run_id if run_id is not None else uuid4().hex
    raw_timely_invalid = int((stats or {}).get("raw_timely_invalid_count", 0))

    results = [
        _check_required_fields(active_run_id, silver_df),
        _check_unique_ids(active_run_id, silver_df),
        _check_product_allowlist(active_run_id, silver_df, allowed_products),
        _check_dates(active_run_id, silver_df),
        _check_timely_domain(active_run_id, silver_df, raw_timely_invalid),
    ]
    return active_run_id, results
