"""Isolated _test PostgreSQL tests for safe upsert, strict gate, and run.py (T008)."""

import os
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from typer.testing import CliRunner

runner = CliRunner()


def require_test_database_url(raw_url: str | None) -> str:
    """Refuse to run destructive tests unless TEST_DATABASE_URL ends with '_test'."""
    if not raw_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be set explicitly (no fallback to DATABASE_URL)."
        )
    db_name = urlparse(raw_url).path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"Refusing destructive tests against database '{db_name}': name must end with '_test'."
        )
    return raw_url


def _get_test_url() -> str:
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres pipeline tests.")
    return require_test_database_url(raw)


def _vec(val: float = 0.25) -> str:
    return "[" + ",".join([f"{val:.4f}"] * 768) + "]"


def test_guard_rejects_missing_or_main_database_url() -> None:
    """Never allow tests to touch main databases like 'voc'."""
    with pytest.raises(RuntimeError, match="no fallback"):
        require_test_database_url(None)
    with pytest.raises(RuntimeError, match="must end with '_test'"):
        require_test_database_url("postgresql+psycopg://voc:pw@127.0.0.1:5432/voc")
    ok = "postgresql+psycopg://voc:pw@127.0.0.1:5433/voc_test"
    assert require_test_database_url(ok) == ok


def test_pipeline_rerun_adds_zero_duplicates_and_preserves_embedding(tmp_path: Path) -> None:
    """Running twice adds 0 duplicates and preserves existing embedding and ingested_at."""
    from load_postgres import upsert_complaints
    from quality import run_quality_checks
    from run import app

    url = _get_test_url()
    engine = create_engine(url, pool_pre_ping=True)
    data_dir = tmp_path / "data"
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample" / "complaints_1k.csv"

    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM quality_checks"))
            conn.execute(text("DELETE FROM response_plans"))
            conn.execute(text("DELETE FROM complaints"))

        # Run 1 on the real 1,000-row sample.
        res1 = runner.invoke(
            app,
            [
                "--source",
                "file",
                "--input",
                str(sample_csv),
                "--data-dir",
                str(data_dir),
                "--database-url",
                url,
            ],
        )
        assert res1.exit_code == 0, res1.output

        with engine.connect() as conn:
            count_1 = conn.execute(text("SELECT count(*) FROM complaints")).scalar_one()
            qc_count_1 = conn.execute(text("SELECT count(*) FROM quality_checks")).scalar_one()
            first_id, first_ingested = conn.execute(
                text(
                    "SELECT complaint_id, ingested_at FROM complaints"
                    " ORDER BY complaint_id LIMIT 1"
                )
            ).one()

        assert count_1 == 1000
        assert qc_count_1 == 5

        # Attach a fake embedding vector onto one row before re-running.
        with engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE complaints SET embedding = CAST(:emb AS vector)"
                    " WHERE complaint_id = :cid"
                ),
                {"emb": _vec(0.25), "cid": first_id},
            )

        # Run 2 on the exact same 1,000-row file -> 0 duplicates, embedding kept!
        res2 = runner.invoke(
            app,
            [
                "--source",
                "file",
                "--input",
                str(sample_csv),
                "--data-dir",
                str(data_dir),
                "--database-url",
                url,
            ],
        )
        assert res2.exit_code == 0, res2.output

        with engine.connect() as conn:
            count_2 = conn.execute(text("SELECT count(*) FROM complaints")).scalar_one()
            qc_count_2 = conn.execute(text("SELECT count(*) FROM quality_checks")).scalar_one()
            after_ingested, has_emb = conn.execute(
                text(
                    "SELECT ingested_at, embedding IS NOT NULL FROM complaints"
                    " WHERE complaint_id = :cid"
                ),
                {"cid": first_id},
            ).one()

        assert count_2 == 1000
        assert qc_count_2 == 10
        assert after_ingested == first_ingested
        assert has_emb is True

        # Confirm updating a mutable field works while still keeping embedding intact.
        updated_df = pd.DataFrame(
            [
                {
                    "complaint_id": first_id,
                    "date_received": date(2026, 7, 10),
                    "product": "Credit card",
                    "sub_product": None,
                    "issue": "Updated test issue",
                    "sub_issue": None,
                    "narrative": "Updated test narrative",
                    "company": "Test Bank",
                    "state": "CA",
                    "zip_code": "94105",
                    "submitted_via": "Web",
                    "company_response": "Closed with monetary relief",
                    "timely_response": True,
                }
            ]
        )
        _, checks = run_quality_checks(
            updated_df, ["Credit card", "Mortgage", "Checking or savings account"]
        )
        assert all(c.passed for c in checks)
        upsert_complaints(engine=engine, silver_df=updated_df)

        with engine.connect() as conn:
            issue, still_has_emb = conn.execute(
                text(
                    "SELECT issue, embedding IS NOT NULL FROM complaints"
                    " WHERE complaint_id = :cid"
                ),
                {"cid": first_id},
            ).one()
        assert issue == "Updated test issue"
        assert still_has_emb is True
    finally:
        engine.dispose()


def test_strict_gate_saves_failed_check_and_skips_loading(tmp_path: Path) -> None:
    """When a quality check fails, save checks, do NOT load complaints, and exit 1."""
    from run import app

    url = _get_test_url()
    engine = create_engine(url, pool_pre_ping=True)
    bad_csv = tmp_path / "bad.csv"
    pd.DataFrame(
        [
            {
                "Complaint ID": "BAD-1",
                "Date received": "2025-06-01",
                "Product": "Credit card",
                "Issue": "Unexpected fee",
                "Timely response?": "Maybe",  # trips timely_response_domain!
            }
        ]
    ).to_csv(bad_csv, index=False)

    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM quality_checks"))
            conn.execute(text("DELETE FROM complaints"))

        res = runner.invoke(
            app,
            [
                "--source",
                "file",
                "--input",
                str(bad_csv),
                "--data-dir",
                str(tmp_path / "data"),
                "--database-url",
                url,
            ],
        )
        assert res.exit_code == 1

        with engine.connect() as conn:
            complaint_count = conn.execute(text("SELECT count(*) FROM complaints")).scalar_one()
            failed_checks = conn.execute(
                text("SELECT check_name FROM quality_checks WHERE passed = false")
            ).scalars().all()

        assert complaint_count == 0
        assert "timely_response_domain" in failed_checks
    finally:
        engine.dispose()


def test_load_fails_clearly_when_tables_missing() -> None:
    """Unmigrated schema raises an actionable error pointing to alembic upgrade head."""
    from load_postgres import SchemaNotInitializedError, ensure_schema_ready

    url = _get_test_url()
    engine = create_engine(url, pool_pre_ping=True)
    try:
        # Use a temporary empty schema so we don't drop public tables.
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS empty_check_tmp CASCADE"))
            conn.execute(text("CREATE SCHEMA empty_check_tmp"))
        empty_engine = create_engine(
            url, connect_args={"options": "-csearch_path=empty_check_tmp"}
        )
        try:
            with pytest.raises(SchemaNotInitializedError, match="alembic upgrade head"):
                ensure_schema_ready(empty_engine)
        finally:
            empty_engine.dispose()
            with engine.begin() as conn:
                conn.execute(text("DROP SCHEMA IF EXISTS empty_check_tmp CASCADE"))
    finally:
        engine.dispose()
