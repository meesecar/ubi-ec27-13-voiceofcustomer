"""Offline + _test Postgres tests for keyword/LLM theme tagging (T001)."""

import os
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock
from urllib.parse import urlparse

import pandas as pd
import pytest
import requests
from sqlalchemy import create_engine, text


def _get_test_url() -> str:
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres theme tests.")
    db_name = urlparse(raw).path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"Refusing destructive tests against database '{db_name}': name must end with '_test'."
        )
    return raw


def test_catalog_has_eight_expected_themes() -> None:
    """THEME_CATALOG defines the exact 8 agreed banking themes."""
    from theme_tagger import THEME_CATALOG

    assert {item.name for item in THEME_CATALOG} == {
        "fraud_or_unauthorized",
        "unexpected_fee",
        "billing_dispute",
        "account_access_or_freeze",
        "payment_or_escrow_issue",
        "customer_service_delay",
        "credit_limit_or_closure",
        "other_unclassified",
    }


def test_keyword_matcher_assigns_expected_themes_and_avoids_substrings() -> None:
    """Keyword rules match business themes accurately and avoid words like 'coffee' -> 'fee'."""
    from theme_tagger import classify_complaint

    # Fraud
    matches = classify_complaint(
        issue="Fraud or scam",
        sub_issue=None,
        narrative="Someone stole my card and made unauthorized charges.",
    )
    assert matches[0].theme == "fraud_or_unauthorized"
    assert matches[0].method == "keyword"
    assert 0.0 <= matches[0].confidence <= 1.0

    # Unexpected fee
    matches = classify_complaint(
        issue="Fees or interest",
        sub_issue="Late fee",
        narrative="They charged an unexpected overdraft fee on my account.",
    )
    assert matches[0].theme == "unexpected_fee"

    # Word-boundary guard: 'coffee' must NOT match 'fee', 'threshold' must NOT match 'hold'.
    matches = classify_complaint(
        issue="General inquiry",
        sub_issue=None,
        narrative="I bought coffee near the branch threshold and had a question.",
    )
    assert matches[0].theme == "other_unclassified"
    assert matches[0].confidence < 0.5


def test_blank_narrative_falls_back_to_issue_and_multiple_matches_save() -> None:
    """Blank narratives still classify using issue text; multi-theme stories return all matches."""
    from theme_tagger import classify_complaint

    no_story = classify_complaint(
        issue="Trouble during payment process",
        sub_issue="Escrow",
        narrative="",
    )
    assert no_story[0].theme == "payment_or_escrow_issue"

    multi = classify_complaint(
        issue="Fees or interest",
        sub_issue=None,
        narrative=(
            "I got a late fee and customer service ignored my calls for weeks with no response."
        ),
    )
    themes = [m.theme for m in multi]
    assert len(themes) >= 2
    assert "unexpected_fee" in themes
    assert "customer_service_delay" in themes
    # Sorted highest confidence first so index 0 is always top-1.
    confidences = [m.confidence for m in multi]
    assert confidences == sorted(confidences, reverse=True)


def test_deterministic_tie_break() -> None:
    """Running classify_complaint twice on identical text gives the exact same order."""
    from theme_tagger import classify_complaint

    first = classify_complaint("Other", None, "Unexpected late fee and double charge error.")
    second = classify_complaint("Other", None, "Unexpected late fee and double charge error.")
    assert first == second


def test_ollama_llm_helper_validates_label_and_handles_offline() -> None:
    """Valid AI theme returns method='llm'; invented labels and offline errors return None."""
    from theme_tagger import suggest_theme_with_ollama

    # 1. Valid reply
    good_resp = MagicMock()
    good_resp.raise_for_status.return_value = None
    good_resp.json.return_value = {"response": "billing_dispute\n"}
    session = MagicMock()
    session.post.return_value = good_resp

    match = suggest_theme_with_ollama(
        issue="Other",
        sub_issue=None,
        narrative="They billed me twice for the same purchase.",
        ollama_base_url="http://localhost:11434",
        model="llama3.2:3b",
        session=session,
    )
    assert match is not None
    assert match.theme == "billing_dispute"
    assert match.method == "llm"
    assert 0.0 <= match.confidence <= 1.0

    # 2. Invented theme name rejected
    bad_resp = MagicMock()
    bad_resp.raise_for_status.return_value = None
    bad_resp.json.return_value = {"response": "aliens_stole_my_card"}
    session.post.return_value = bad_resp
    assert (
        suggest_theme_with_ollama(
            "Other", None, "Weird text", "http://localhost:11434", "llama3.2:3b", session=session
        )
        is None
    )

    # 3. Ollama offline / unreachable -> returns None cleanly (no crash)
    session.post.side_effect = requests.ConnectionError("connection refused")
    assert (
        suggest_theme_with_ollama(
            "Other", None, "Text", "http://localhost:11434", "llama3.2:3b", session=session
        )
        is None
    )


def test_write_theme_summary_gold_matches_silver_count(tmp_path: Path) -> None:
    """Gold theme_summary counts equal total silver rows with real theme labels."""
    from theme_tagger import write_theme_summary_gold

    silver_df = pd.DataFrame(
        [
            {
                "complaint_id": "1",
                "product": "Credit card",
                "issue": "Fees or interest",
                "sub_issue": None,
                "narrative": "Unexpected late fee charged.",
            },
            {
                "complaint_id": "2",
                "product": "Mortgage",
                "issue": "Trouble during payment process",
                "sub_issue": "Escrow",
                "narrative": "My escrow payment was wrong.",
            },
        ]
    )
    out = tmp_path / "gold" / "theme_summary.parquet"
    summary = write_theme_summary_gold(silver_df, out)

    assert out.exists()
    assert int(summary["complaint_count"].sum()) == 2
    assert set(summary["theme"]) == {"unexpected_fee", "payment_or_escrow_issue"}


def test_tag_complaints_in_db_is_idempotent() -> None:
    """Seeding themes + tagging twice adds zero duplicates in themes or complaint_themes."""
    from theme_tagger import tag_complaints_in_db

    url = _get_test_url()
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM complaint_themes"))
            conn.execute(text("DELETE FROM response_plans"))
            conn.execute(text("DELETE FROM complaints"))
            conn.execute(text("DELETE FROM themes"))
            conn.execute(
                text(
                    "INSERT INTO complaints"
                    " (complaint_id, date_received, product, issue, narrative)"
                    " VALUES"
                    " ('T-1', :dt, 'Credit card', 'Fees or interest',"
                    "  'Unexpected late fee on my statement'),"
                    " ('T-2', :dt, 'Mortgage', 'Trouble during payment process',"
                    "  'Escrow shortage notice sent incorrectly')"
                ),
                {"dt": date(2026, 7, 1)},
            )

        first = tag_complaints_in_db(engine)
        second = tag_complaints_in_db(engine)

        with engine.connect() as conn:
            theme_count = conn.execute(text("SELECT count(*) FROM themes")).scalar_one()
            link_count = conn.execute(text("SELECT count(*) FROM complaint_themes")).scalar_one()

        assert theme_count == 8
        assert first["themes_seeded"] == 8
        assert second["themes_seeded"] == 8
        assert link_count >= 2
        assert first["links_upserted"] == second["links_upserted"]
        assert link_count == first["links_upserted"]
    finally:
        engine.dispose()
