"""Build gold summary Parquet tables from clean silver complaints (T003)."""

from pathlib import Path

import pandas as pd


def build_gold_summaries(
    silver_df: pd.DataFrame,
    monthly_trends_path: Path,
    theme_summary_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create monthly_issue_trends and theme_summary tables whose counts match silver."""
    working = silver_df.copy()

    if working.empty:
        monthly_df = pd.DataFrame(
            columns=["month", "product", "issue", "state", "complaint_count"]
        )
        theme_df = pd.DataFrame(columns=["theme", "product", "complaint_count"])
    else:
        working["month"] = pd.to_datetime(working["date_received"]).dt.strftime("%Y-%m")
        # Group missing states as 'UNKNOWN' so every complaint is still counted.
        working["state"] = working["state"].fillna("UNKNOWN")

        monthly_df = (
            working.groupby(["month", "product", "issue", "state"], as_index=False)
            .size()
            .rename(columns={"size": "complaint_count"})
            .sort_values(["month", "product", "issue", "state"])
            .reset_index(drop=True)
        )

        # Theme tagging arrives in feature 004-themes; start with 'untagged' counts.
        theme_df = (
            working.groupby(["product"], as_index=False)
            .size()
            .rename(columns={"size": "complaint_count"})
        )
        theme_df.insert(0, "theme", "untagged")
        theme_df = theme_df.sort_values(["product"]).reset_index(drop=True)

    monthly_trends_path.parent.mkdir(parents=True, exist_ok=True)
    theme_summary_path.parent.mkdir(parents=True, exist_ok=True)
    monthly_df.to_parquet(monthly_trends_path, index=False)
    theme_df.to_parquet(theme_summary_path, index=False)

    return monthly_df, theme_df
