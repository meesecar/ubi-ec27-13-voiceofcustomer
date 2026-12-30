"""Clean raw CFPB CSV rows (bronze) into a typed Parquet table (silver) (T003)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd

# Maps CFPB CSV column headers (lowercased) to our database column names.
COLUMN_MAP: dict[str, str] = {
    "complaint id": "complaint_id",
    "complaint_id": "complaint_id",
    "date received": "date_received",
    "date_received": "date_received",
    "product": "product",
    "sub-product": "sub_product",
    "sub_product": "sub_product",
    "issue": "issue",
    "sub-issue": "sub_issue",
    "sub_issue": "sub_issue",
    "consumer complaint narrative": "narrative",
    "complaint_what_happened": "narrative",
    "narrative": "narrative",
    "company": "company",
    "state": "state",
    "zip code": "zip_code",
    "zip_code": "zip_code",
    "submitted via": "submitted_via",
    "submitted_via": "submitted_via",
    "company response to consumer": "company_response",
    "company_response": "company_response",
    "timely response?": "timely_response",
    "timely": "timely_response",
    "timely_response": "timely_response",
}

REQUIRED_COLUMNS = ("complaint_id", "date_received", "product", "issue")
OPTIONAL_TEXT_COLUMNS = (
    "sub_product",
    "sub_issue",
    "narrative",
    "company",
    "state",
    "zip_code",
    "submitted_via",
    "company_response",
)
SILVER_COLUMNS = [
    "complaint_id",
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
]


def _clean_text(value: Any) -> str | None:
    """Trim surrounding spaces and convert empty text to None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


def _parse_timely(value: Any) -> tuple[bool | None, bool]:
    """Return (parsed_bool_or_none, was_invalid)."""
    if value is None or pd.isna(value):
        return None, False
    lowered = str(value).strip().lower()
    if lowered in {"yes", "true", "1"}:
        return True, False
    if lowered in {"no", "false", "0"}:
        return False, False
    return None, True


def clean_bronze_to_silver(
    input_csv: Path,
    output_parquet: Path,
    allowed_products: Sequence[str],
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Read a raw CSV, clean and filter it, save silver Parquet, and return stats."""
    if not input_csv.exists():
        raise FileNotFoundError(f"Input CSV not found: {input_csv}")

    # Read everything as text so ZIP codes keep leading zeros and blanks stay "".
    raw_df = pd.read_csv(input_csv, dtype=str, keep_default_na=False)
    input_rows = len(raw_df)

    # Rename messy CFPB headers to our clean database column names.
    renamed: dict[str, str] = {}
    for col in raw_df.columns:
        key = col.strip().lower()
        if key in COLUMN_MAP:
            renamed[col] = COLUMN_MAP[key]
    df = raw_df.rename(columns=renamed)

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Input CSV is missing required columns: {missing}")

    # Ensure optional columns always exist so downstream code can rely on the same schema.
    for col in (*OPTIONAL_TEXT_COLUMNS, "timely_response"):
        if col not in df.columns:
            df[col] = ""

    # Trim text and turn blanks into None.
    for col in (*REQUIRED_COLUMNS, *OPTIONAL_TEXT_COLUMNS, "timely_response"):
        if col == "date_received":
            continue
        df[col] = df[col].map(_clean_text)

    # Parse dates safely; bad dates become NaT (Not a Time).
    parsed_dates = pd.to_datetime(df["date_received"].map(_clean_text), errors="coerce")
    df["date_received"] = [
        None if pd.isna(value) else value.date() for value in parsed_dates
    ]

    # Step 1: drop rows missing required fields or having an unreadable date.
    valid_mask = (
        df["complaint_id"].notna()
        & df["date_received"].notna()
        & df["product"].notna()
        & df["issue"].notna()
    )
    dropped_invalid = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    # Step 2: keep only our 3 allowed bank products.
    allowed_set = {p.strip() for p in allowed_products if p.strip()}
    product_mask = df["product"].isin(allowed_set)
    dropped_disallowed = int((~product_mask).sum())
    df = df.loc[product_mask].copy()

    # Step 3: convert "Yes"/"No"/blank into True/False/None and count weird values.
    timely_results = [_parse_timely(v) for v in df["timely_response"]]
    df["timely_response"] = pd.Series(
        [item[0] for item in timely_results], index=df.index, dtype=object
    )
    raw_timely_invalid = sum(1 for item in timely_results if item[1])

    # Step 4: drop duplicate complaint_id rows, keeping the last (most recent) one.
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["complaint_id"], keep="last").reset_index(drop=True)
    dropped_duplicates = before_dedup - len(df)

    silver_df = df[SILVER_COLUMNS].copy()
    # Convert empty optional text values to real Python None (not NaN) for clean DB loading.
    for col in OPTIONAL_TEXT_COLUMNS:
        silver_df[col] = pd.Series(
            [None if pd.isna(v) else v for v in silver_df[col]],
            index=silver_df.index,
            dtype=object,
        )

    output_parquet.parent.mkdir(parents=True, exist_ok=True)
    silver_df.to_parquet(output_parquet, index=False)

    stats = {
        "input_rows": input_rows,
        "dropped_invalid_rows": dropped_invalid,
        "dropped_disallowed_product": dropped_disallowed,
        "dropped_duplicates": dropped_duplicates,
        "raw_timely_invalid_count": raw_timely_invalid,
        "output_rows": len(silver_df),
    }
    return silver_df, stats
