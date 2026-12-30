"""Offline tests for the 5 automated data quality checks (T004)."""

from datetime import date, timedelta

import pandas as pd

ALLOWED_PRODUCTS = [
    "Credit card",
    "Mortgage",
    "Checking or savings account",
]


def _make_clean_silver() -> pd.DataFrame:
    """Return a tiny 2-row silver DataFrame that passes every check."""
    return pd.DataFrame(
        [
            {
                "complaint_id": "1001",
                "date_received": date(2025, 2, 15),
                "product": "Credit card",
                "issue": "Unexpected fee",
                "timely_response": True,
            },
            {
                "complaint_id": "1002",
                "date_received": date(2025, 3, 1),
                "product": "Mortgage",
                "issue": "Trouble during payment process",
                "timely_response": None,
            },
        ]
    )


def _by_name(results):
    return {item.check_name: item for item in results}


def test_all_five_checks_pass_on_clean_data() -> None:
    """Clean silver rows produce 5 passing check results sharing one run_id."""
    from quality import all_checks_passed, run_quality_checks

    run_id, results = run_quality_checks(
        silver_df=_make_clean_silver(),
        allowed_products=ALLOWED_PRODUCTS,
        stats={"raw_timely_invalid_count": 0},
    )

    assert len(run_id) > 0
    assert len(results) == 5
    assert {r.run_id for r in results} == {run_id}
    assert {r.check_name for r in results} == {
        "non_null_required_fields",
        "unique_complaint_id",
        "product_allowlist",
        "valid_date_received",
        "timely_response_domain",
    }
    assert all_checks_passed(results) is True


def test_empty_dataset_fails_required_fields_check() -> None:
    """An empty silver DataFrame must fail so we never silently load nothing."""
    from quality import all_checks_passed, run_quality_checks

    empty = _make_clean_silver().iloc[0:0]
    _, results = run_quality_checks(empty, ALLOWED_PRODUCTS)

    check = _by_name(results)["non_null_required_fields"]
    assert check.passed is False
    assert all_checks_passed(results) is False


def test_each_rule_catches_its_matching_bad_row() -> None:
    """Injecting one violation trips the exact matching quality check."""
    from quality import all_checks_passed, run_quality_checks

    # 1. Missing required field (blank issue).
    df_null = _make_clean_silver()
    df_null.loc[0, "issue"] = None
    _, res = run_quality_checks(df_null, ALLOWED_PRODUCTS)
    assert _by_name(res)["non_null_required_fields"].passed is False
    assert all_checks_passed(res) is False

    # 2. Duplicate complaint_id.
    df_dup = _make_clean_silver()
    df_dup.loc[1, "complaint_id"] = "1001"
    _, res = run_quality_checks(df_dup, ALLOWED_PRODUCTS)
    assert _by_name(res)["unique_complaint_id"].passed is False
    assert all_checks_passed(res) is False

    # 3. Disallowed product.
    df_prod = _make_clean_silver()
    df_prod.loc[0, "product"] = "Debt collection"
    _, res = run_quality_checks(df_prod, ALLOWED_PRODUCTS)
    assert _by_name(res)["product_allowlist"].passed is False
    assert all_checks_passed(res) is False

    # 4. Out-of-range dates (too old or in the future).
    df_old = _make_clean_silver()
    df_old.loc[0, "date_received"] = date(2005, 1, 1)
    _, res = run_quality_checks(df_old, ALLOWED_PRODUCTS)
    assert _by_name(res)["valid_date_received"].passed is False

    df_future = _make_clean_silver()
    df_future.loc[0, "date_received"] = date.today() + timedelta(days=30)
    _, res = run_quality_checks(df_future, ALLOWED_PRODUCTS)
    assert _by_name(res)["valid_date_received"].passed is False

    # 5a. Bad timely_response value directly in silver.
    df_timely = _make_clean_silver()
    df_timely["timely_response"] = df_timely["timely_response"].astype(object)
    df_timely.loc[0, "timely_response"] = "Maybe"
    _, res = run_quality_checks(df_timely, ALLOWED_PRODUCTS)
    assert _by_name(res)["timely_response_domain"].passed is False

    # 5b. Bad timely_response caught earlier during cleaning stats.
    _, res = run_quality_checks(
        _make_clean_silver(),
        ALLOWED_PRODUCTS,
        stats={"raw_timely_invalid_count": 2},
    )
    timely_check = _by_name(res)["timely_response_domain"]
    assert timely_check.passed is False
    assert timely_check.metric_value == 2.0
