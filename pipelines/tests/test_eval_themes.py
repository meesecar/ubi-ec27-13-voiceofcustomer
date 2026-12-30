"""Offline tests for the 50-row theme accuracy evaluator (T004)."""

from pathlib import Path

import pandas as pd
import pytest


def test_eval_computes_exact_agreement_and_lists_mismatches(tmp_path: Path) -> None:
    """Evaluator reports correct count, percentage, pass/fail, and mismatches."""
    from eval_themes import evaluate_labels_csv

    csv_path = tmp_path / "labels.csv"
    pd.DataFrame(
        [
            {
                "complaint_id": "1",
                "product": "Credit card",
                "issue": "Fees or interest",
                "sub_issue": "Late fee",
                "narrative": "Unexpected late fee charged.",
                "human_theme": "unexpected_fee",
            },
            {
                "complaint_id": "2",
                "product": "Mortgage",
                "issue": "Trouble during payment process",
                "sub_issue": "Escrow",
                "narrative": "My escrow payment doubled.",
                "human_theme": "payment_or_escrow_issue",
            },
            {
                "complaint_id": "3",
                "product": "Credit card",
                "issue": "Fees or interest",
                "sub_issue": "Late fee",
                "narrative": "Late fee posted.",
                "human_theme": "fraud_or_unauthorized",  # intentional mismatch
            },
            {
                "complaint_id": "4",
                "product": "Checking or savings account",
                "issue": "Managing an account",
                "sub_issue": "Deposits and withdrawals",
                "narrative": "My account is frozen.",
                "human_theme": "account_access_or_freeze",
            },
        ]
    ).to_csv(csv_path, index=False)

    report = evaluate_labels_csv(csv_path, threshold=0.75)

    assert report["total"] == 4
    assert report["correct"] == 3
    assert report["agreement"] == pytest.approx(0.75)
    assert report["passed"] is True
    assert len(report["mismatches"]) == 1
    assert report["mismatches"][0]["complaint_id"] == "3"


def test_eval_rejects_typo_in_human_theme(tmp_path: Path) -> None:
    """Invalid human theme labels raise ValueError loudly instead of hiding typos."""
    from eval_themes import evaluate_labels_csv

    csv_path = tmp_path / "bad_labels.csv"
    pd.DataFrame(
        [
            {
                "complaint_id": "1",
                "product": "Credit card",
                "issue": "Fees or interest",
                "sub_issue": "",
                "narrative": "Fee.",
                "human_theme": "unexpeced_fee_typo",
            }
        ]
    ).to_csv(csv_path, index=False)

    with pytest.raises(ValueError, match="Unknown human_theme"):
        evaluate_labels_csv(csv_path)


def test_eval_fails_when_below_threshold(tmp_path: Path) -> None:
    """passed is False when agreement falls below 75%."""
    from eval_themes import evaluate_labels_csv

    csv_path = tmp_path / "low.csv"
    pd.DataFrame(
        [
            {
                "complaint_id": "1",
                "product": "Credit card",
                "issue": "Fees or interest",
                "sub_issue": "",
                "narrative": "Unexpected late fee.",
                "human_theme": "customer_service_delay",
            }
        ]
    ).to_csv(csv_path, index=False)

    report = evaluate_labels_csv(csv_path, threshold=0.75)
    assert report["passed"] is False
    assert report["agreement"] == 0.0
