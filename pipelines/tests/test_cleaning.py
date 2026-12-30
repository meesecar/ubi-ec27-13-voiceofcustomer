"""Offline tests for bronze -> silver cleaning and silver -> gold summaries (T002)."""

from pathlib import Path

import pandas as pd

ALLOWED_PRODUCTS = [
    "Credit card",
    "Mortgage",
    "Checking or savings account",
]


def _write_raw_csv(path: Path) -> None:
    """Write a tiny messy CFPB-style CSV covering all cleaning edge cases."""
    rows = [
        # Valid row with extra spaces, long territory state, and empty optional fields.
        {
            "Complaint ID": " 1001 ",
            "Date received": "2025-02-14",
            "Product": " Credit card ",
            "Sub-product": "  ",
            "Issue": " Unexpected fee ",
            "Sub-issue": "",
            "Consumer complaint narrative": "  Charged twice!  ",
            "Company": " Acme Bank ",
            "State": "UNITED STATES MINOR OUTLYING ISLANDS",
            "ZIP code": "96898",
            "Submitted via": "Web",
            "Company response to consumer": "Closed with explanation",
            "Timely response?": "Yes",
        },
        # Duplicate of 1001 (should replace the first one — keep last).
        {
            "Complaint ID": "1001",
            "Date received": "2025-02-15",
            "Product": "Credit card",
            "Sub-product": "General-purpose credit card",
            "Issue": "Unexpected fee",
            "Sub-issue": "",
            "Consumer complaint narrative": "Updated narrative",
            "Company": "Acme Bank",
            "State": "UNITED STATES MINOR OUTLYING ISLANDS",
            "ZIP code": "96898",
            "Submitted via": "Web",
            "Company response to consumer": "Closed with monetary relief",
            "Timely response?": "Yes",
        },
        # Valid Mortgage row with missing state and blank timely response.
        {
            "Complaint ID": "1002",
            "Date received": "2025-02-20",
            "Product": "Mortgage",
            "Sub-product": "Conventional home mortgage",
            "Issue": "Trouble during payment process",
            "Sub-issue": "",
            "Consumer complaint narrative": "",
            "Company": "HomeLoan Co",
            "State": "",
            "ZIP code": "",
            "Submitted via": "Phone",
            "Company response to consumer": "",
            "Timely response?": "",
        },
        # Valid Checking row with "No" timely response.
        {
            "Complaint ID": "1003",
            "Date received": "2025-03-01",
            "Product": "Checking or savings account",
            "Sub-product": "Checking account",
            "Issue": "Managing an account",
            "Sub-issue": "Deposits and withdrawals",
            "Consumer complaint narrative": "Hold lasted 10 days",
            "Company": "Acme Bank",
            "State": "CA",
            "ZIP code": "94105",
            "Submitted via": "Web",
            "Company response to consumer": "Closed with explanation",
            "Timely response?": "No",
        },
        # Wrong product (must be filtered out).
        {
            "Complaint ID": "1004",
            "Date received": "2025-03-02",
            "Product": "Debt collection",
            "Sub-product": "",
            "Issue": "Attempts to collect debt not owed",
            "Sub-issue": "",
            "Consumer complaint narrative": "Ignore me",
            "Company": "Collector LLC",
            "State": "NY",
            "ZIP code": "10001",
            "Submitted via": "Web",
            "Company response to consumer": "Closed",
            "Timely response?": "Yes",
        },
        # Bad date (must be dropped).
        {
            "Complaint ID": "1005",
            "Date received": "not-a-date",
            "Product": "Credit card",
            "Sub-product": "",
            "Issue": "Billing dispute",
            "Sub-issue": "",
            "Consumer complaint narrative": "",
            "Company": "Acme Bank",
            "State": "TX",
            "ZIP code": "73301",
            "Submitted via": "Web",
            "Company response to consumer": "",
            "Timely response?": "Yes",
        },
        # Missing Complaint ID (must be dropped).
        {
            "Complaint ID": "   ",
            "Date received": "2025-03-03",
            "Product": "Credit card",
            "Sub-product": "",
            "Issue": "Billing dispute",
            "Sub-issue": "",
            "Consumer complaint narrative": "",
            "Company": "Acme Bank",
            "State": "FL",
            "ZIP code": "33101",
            "Submitted via": "Web",
            "Company response to consumer": "",
            "Timely response?": "Maybe",
        },
        # Missing Issue (must be dropped).
        {
            "Complaint ID": "1007",
            "Date received": "2025-03-04",
            "Product": "Mortgage",
            "Sub-product": "",
            "Issue": "",
            "Sub-issue": "",
            "Consumer complaint narrative": "",
            "Company": "HomeLoan Co",
            "State": "WA",
            "ZIP code": "98101",
            "Submitted via": "Web",
            "Company response to consumer": "",
            "Timely response?": "Yes",
        },
    ]
    pd.DataFrame(rows).to_csv(path, index=False)


def test_storage_creates_medallion_folders(tmp_path: Path) -> None:
    """MedallionPaths builds bronze, silver, gold, and sample paths inside the given root."""
    from storage import MedallionPaths

    paths = MedallionPaths(tmp_path / "data")
    paths.ensure_dirs()

    assert paths.bronze_dir.is_dir()
    assert paths.silver_dir.is_dir()
    assert paths.gold_dir.is_dir()
    assert paths.sample_dir.is_dir()
    assert paths.silver_file == paths.silver_dir / "complaints.parquet"
    assert paths.monthly_trends_file == paths.gold_dir / "monthly_issue_trends.parquet"
    assert paths.theme_summary_file == paths.gold_dir / "theme_summary.parquet"


def test_bronze_to_silver_cleans_filters_and_deduplicates(tmp_path: Path) -> None:
    """Cleaning keeps only valid, allowlisted, deduplicated rows with proper types."""
    from bronze_to_silver import clean_bronze_to_silver

    raw_csv = tmp_path / "raw.csv"
    silver_out = tmp_path / "silver" / "complaints.parquet"
    _write_raw_csv(raw_csv)

    silver_df, stats = clean_bronze_to_silver(
        input_csv=raw_csv,
        output_parquet=silver_out,
        allowed_products=ALLOWED_PRODUCTS,
    )

    assert silver_out.exists()
    assert list(silver_df["complaint_id"]) == ["1001", "1002", "1003"]
    assert stats["input_rows"] == 8
    assert stats["dropped_disallowed_product"] == 1
    assert stats["dropped_invalid_rows"] == 3
    assert stats["dropped_duplicates"] == 1

    row_1001 = silver_df.loc[silver_df["complaint_id"] == "1001"].iloc[0]
    assert row_1001["narrative"] == "Updated narrative"
    assert row_1001["state"] == "UNITED STATES MINOR OUTLYING ISLANDS"
    assert str(row_1001["date_received"]) == "2025-02-15"
    assert bool(row_1001["timely_response"]) is True
    assert row_1001["sub_issue"] is None

    row_1002 = silver_df.loc[silver_df["complaint_id"] == "1002"].iloc[0]
    assert row_1002["state"] is None
    assert row_1002["narrative"] is None
    assert row_1002["timely_response"] is None

    row_1003 = silver_df.loc[silver_df["complaint_id"] == "1003"].iloc[0]
    assert bool(row_1003["timely_response"]) is False

    # Reading back the saved Parquet keeps the same row count and column names.
    loaded = pd.read_parquet(silver_out)
    assert len(loaded) == 3
    assert "complaint_id" in loaded.columns


def test_bronze_to_silver_tracks_unexpected_timely_response(tmp_path: Path) -> None:
    """Unexpected timely_response text on an otherwise valid row is counted for quality checks."""
    from bronze_to_silver import clean_bronze_to_silver

    raw_csv = tmp_path / "bad_timely.csv"
    pd.DataFrame(
        [
            {
                "Complaint ID": "2001",
                "Date received": "2025-04-01",
                "Product": "Credit card",
                "Issue": "Billing dispute",
                "Timely response?": "Maybe",
            }
        ]
    ).to_csv(raw_csv, index=False)

    silver_df, stats = clean_bronze_to_silver(
        input_csv=raw_csv,
        output_parquet=tmp_path / "complaints.parquet",
        allowed_products=ALLOWED_PRODUCTS,
    )

    assert len(silver_df) == 1
    assert silver_df.iloc[0]["timely_response"] is None
    assert stats["raw_timely_invalid_count"] == 1


def test_silver_to_gold_reconciles_totals_with_silver(tmp_path: Path) -> None:
    """Gold monthly trends and theme summary counts must match the exact silver row count."""
    from bronze_to_silver import clean_bronze_to_silver
    from silver_to_gold import build_gold_summaries

    raw_csv = tmp_path / "raw.csv"
    _write_raw_csv(raw_csv)
    silver_df, _ = clean_bronze_to_silver(
        input_csv=raw_csv,
        output_parquet=tmp_path / "silver" / "complaints.parquet",
        allowed_products=ALLOWED_PRODUCTS,
    )

    monthly_path = tmp_path / "gold" / "monthly_issue_trends.parquet"
    theme_path = tmp_path / "gold" / "theme_summary.parquet"
    monthly_df, theme_df = build_gold_summaries(
        silver_df=silver_df,
        monthly_trends_path=monthly_path,
        theme_summary_path=theme_path,
    )

    assert monthly_path.exists()
    assert theme_path.exists()
    assert int(monthly_df["complaint_count"].sum()) == len(silver_df)
    assert int(theme_df["complaint_count"].sum()) == len(silver_df)
    assert set(monthly_df.columns) == {"month", "product", "issue", "state", "complaint_count"}
    assert set(theme_df.columns) == {"theme", "product", "complaint_count"}
    # Missing state is grouped under 'UNKNOWN' so counts are never silently dropped.
    assert "UNKNOWN" in set(monthly_df["state"])
    assert set(theme_df["theme"]) == {"untagged"}
