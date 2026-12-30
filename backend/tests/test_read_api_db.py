"""Live _test PostgreSQL tests for GET /trends, GET /complaints, and AC-03 Gold match (T002)."""

import os
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import bcrypt
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.config import EnvironmentSettings, get_settings
from app.core.security import create_access_token
from app.main import create_app
from app.models import Complaint, ComplaintTheme, ResponsePlan, Theme, User

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _get_optional_test_url() -> str:
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres read API tests.")
    db_name = urlparse(raw).path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"Refusing tests against database '{db_name}': name must end with '_test'."
        )
    return raw


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture(scope="module")
def seeded_read_client():
    """Migrate voc_test, load fixtures, yield (client, auth_headers), then clean up."""
    from app.core.deps import get_db

    db_url = _get_optional_test_url()
    command.upgrade(_make_alembic_config(db_url), "head")

    engine = create_engine(db_url, pool_pre_ping=True)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    test_ids = ["READ-1001", "READ-1002", "READ-1003", "READ-1004", "READ-1005"]
    test_theme_names = ["unexpected_fee_t002", "billing_dispute_t002", "fraud_t002"]
    test_email = "read-api-tester@example.local"

    with session_local() as db:
        # Clear any leftover rows from an interrupted previous run.
        _cleanup(db, test_ids, test_theme_names, test_email)

        pw_hash = bcrypt.hashpw(b"reader-pass", bcrypt.gensalt()).decode("utf-8")
        user = User(
            email=test_email,
            full_name="Read Tester",
            password_hash=pw_hash,
            role="handler",
            is_active=True,
        )
        db.add(user)
        db.flush()

        t_fee = Theme(name="unexpected_fee_t002", description="Fees", keywords=["fee"])
        t_bill = Theme(name="billing_dispute_t002", description="Billing", keywords=["bill"])
        t_fraud = Theme(name="fraud_t002", description="Fraud", keywords=["fraud"])
        db.add_all([t_fee, t_bill, t_fraud])
        db.flush()

        long_narrative = "Unexpected overdraft fee charged twice! " + ("details " * 40)
        complaints = [
            Complaint(
                complaint_id="READ-1001",
                date_received=date(2026, 7, 10),
                product="Credit card",
                sub_product="General-purpose credit card",
                issue="Fees or interest",
                sub_issue="Problem with fees",
                narrative=long_narrative,
                company="Bank Alpha",
                state="CA",
                zip_code="90210",
                submitted_via="Web",
                company_response="Closed with explanation",
                timely_response=True,
            ),
            Complaint(
                complaint_id="READ-1002",
                date_received=date(2026, 7, 10),
                product="Credit card",
                sub_product="Store credit card",
                issue="Billing dispute",
                sub_issue=None,
                narrative="100% wrong charge on my July statement.",
                company="Bank Beta",
                state="NY",
                zip_code="10001",
                submitted_via="Web",
                company_response="In progress",
                timely_response=True,
            ),
            Complaint(
                complaint_id="READ-1003",
                date_received=date(2026, 6, 15),
                product="Mortgage",
                sub_product="Conventional home mortgage",
                issue="Struggling to pay mortgage",
                sub_issue=None,
                narrative="Payment was applied late despite autopay.",
                company="Bank Alpha",
                state=None,  # Must appear as 'UNKNOWN' in GET /trends to match Gold
                zip_code=None,
                submitted_via="Phone",
                company_response="Closed with explanation",
                timely_response=False,
            ),
            Complaint(
                complaint_id="READ-1004",
                date_received=date(2026, 6, 20),
                product="Checking or savings account",
                sub_product="Checking account",
                issue="Managing an account",
                sub_issue="Deposits and withdrawals",
                narrative="Account frozen with no notice.",
                company="Bank Gamma",
                state="TX",
                zip_code="73301",
                submitted_via="Web",
                company_response="Closed with explanation",
                timely_response=True,
            ),
            Complaint(
                complaint_id="READ-1005",
                date_received=date(2026, 7, 25),
                product="Credit card",
                sub_product="General-purpose credit card",
                issue="Fees or interest",
                sub_issue="Unexpected charge",
                narrative="Card hacked for online purchase.",
                company="Bank Alpha",
                state="CA",
                zip_code="94105",
                submitted_via="Web",
                company_response="Closed with monetary relief",
                timely_response=True,
            ),
        ]
        db.add_all(complaints)
        db.flush()

        # Assign themes: READ-1001 gets 2 themes (top-1 tie broken alphabetically:
        # billing_dispute_t002 vs unexpected_fee_t002 -> billing_dispute_t002 wins).
        # READ-1004 has no theme -> 'untagged' in by_theme.
        db.add_all(
            [
                ComplaintTheme(
                    complaint_id="READ-1001",
                    theme_id=t_fee.id,
                    method="keyword",
                    confidence=0.80,
                ),
                ComplaintTheme(
                    complaint_id="READ-1001",
                    theme_id=t_bill.id,
                    method="keyword",
                    confidence=0.80,
                ),
                ComplaintTheme(
                    complaint_id="READ-1002",
                    theme_id=t_bill.id,
                    method="keyword",
                    confidence=0.90,
                ),
                ComplaintTheme(
                    complaint_id="READ-1003",
                    theme_id=t_fee.id,
                    method="manual",
                    confidence=0.70,
                ),
                ComplaintTheme(
                    complaint_id="READ-1005",
                    theme_id=t_fraud.id,
                    method="llm",
                    confidence=0.95,
                ),
            ]
        )
        # Attach a draft plan to READ-1001 (allowed to delete in teardown).
        db.add(
            ResponsePlan(
                complaint_id="READ-1001",
                created_by=user.id,
                plan_summary="Acknowledge fee and review waiver eligibility.",
                draft_reply="Thank you for contacting us about the fee.",
                citations=[],
                status="draft",
            )
        )
        db.commit()
        user_id = user.id

    os.environ.setdefault("POSTGRES_USER", "voc")
    os.environ.setdefault("POSTGRES_PASSWORD", "test_db_pw")
    os.environ.setdefault("POSTGRES_DB", "voc_test")
    os.environ["DATABASE_URL"] = db_url
    os.environ["JWT_SECRET"] = "read-api-test-jwt-secret"
    os.environ["JWT_EXPIRE_MINUTES"] = "60"
    get_settings.cache_clear()

    def _override_db():
        with session_local() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: EnvironmentSettings(_env_file=None)

    token = create_access_token(
        subject=str(user_id),
        email=test_email,
        role="handler",
        secret="read-api-test-jwt-secret",
        expires_minutes=60,
    )
    headers = {"Authorization": f"Bearer {token}"}

    try:
        with TestClient(app) as client:
            yield client, headers
    finally:
        with session_local() as db:
            _cleanup(db, test_ids, test_theme_names, test_email)
        engine.dispose()
        get_settings.cache_clear()


def _cleanup(db: Session, test_ids: list[str], theme_names: list[str], email: str) -> None:
    db.execute(delete(ResponsePlan).where(ResponsePlan.complaint_id.in_(test_ids)))
    db.execute(delete(ComplaintTheme).where(ComplaintTheme.complaint_id.in_(test_ids)))
    db.execute(delete(Complaint).where(Complaint.complaint_id.in_(test_ids)))
    db.execute(delete(Theme).where(Theme.name.in_(theme_names)))
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        db.delete(user)
    db.commit()


def test_trends_match_gold_totals_including_unknown_and_top1_theme(seeded_read_client) -> None:
    """GET /trends totals match Gold monthly + theme_summary semantics exactly [AC-03]."""
    client, headers = seeded_read_client
    resp = client.get("/trends?date_from=2026-06-01&date_to=2026-07-31", headers=headers)
    assert resp.status_code == 200
    body = resp.json()

    assert body["total_complaints"] == 5

    by_product = {b["label"]: b["count"] for b in body["by_product"]}
    assert by_product == {
        "Credit card": 3,
        "Checking or savings account": 1,
        "Mortgage": 1,
    }
    assert sum(by_product.values()) == body["total_complaints"]

    by_state = {b["label"]: b["count"] for b in body["by_state"]}
    assert by_state == {"CA": 2, "NY": 1, "TX": 1, "UNKNOWN": 1}
    assert sum(by_state.values()) == body["total_complaints"]

    by_month = [(b["label"], b["count"]) for b in body["by_month"]]
    assert by_month == [("2026-06", 2), ("2026-07", 3)]

    by_theme = {b["label"]: b["count"] for b in body["by_theme"]}
    assert by_theme == {
        "billing_dispute_t002": 2,  # READ-1001 (tie-break) + READ-1002
        "fraud_t002": 1,  # READ-1005
        "unexpected_fee_t002": 1,  # READ-1003
        "untagged": 1,  # READ-1004
    }
    assert sum(by_theme.values()) == body["total_complaints"]

    filters = body["available_filters"]
    assert "Credit card" in filters["products"]
    assert "UNKNOWN" in filters["states"]
    assert "fraud_t002" in filters["themes"]


def test_complaints_pagination_and_filters_are_deterministic(seeded_read_client) -> None:
    """Pagination never overlaps/skips and filters narrow results cleanly."""
    client, headers = seeded_read_client
    base = "/complaints?date_from=2026-06-01&date_to=2026-07-31"

    p1 = client.get(f"{base}&page=1&page_size=2", headers=headers)
    p2 = client.get(f"{base}&page=2&page_size=2", headers=headers)
    p3 = client.get(f"{base}&page=3&page_size=2", headers=headers)
    assert p1.status_code == p2.status_code == p3.status_code == 200

    b1, b2, b3 = p1.json(), p2.json(), p3.json()
    assert b1["total"] == 5
    assert b1["total_pages"] == 3
    ids1 = [r["complaint_id"] for r in b1["items"]]
    ids2 = [r["complaint_id"] for r in b2["items"]]
    ids3 = [r["complaint_id"] for r in b3["items"]]
    assert ids1 == ["READ-1005", "READ-1002"]
    assert ids2 == ["READ-1001", "READ-1004"]
    assert ids3 == ["READ-1003"]
    assert len(set(ids1 + ids2 + ids3)) == 5

    # Ensure list view truncates narrative and omits embedding
    read_1001_item = b2["items"][0]
    assert read_1001_item["complaint_id"] == "READ-1001"
    assert len(read_1001_item["narrative_preview"]) <= 240
    assert read_1001_item["narrative_preview"].endswith("...")
    assert "embedding" not in read_1001_item

    # Filter by UNKNOWN state
    unk = client.get(f"{base}&state=UNKNOWN", headers=headers).json()
    assert [r["complaint_id"] for r in unk["items"]] == ["READ-1003"]

    # Filter by literal '%' character in q search (must not act as SQL wildcard matching all rows)
    pct = client.get(f"{base}&q=100%25", headers=headers).json()
    assert [r["complaint_id"] for r in pct["items"]] == ["READ-1002"]

    # Filter by theme
    themed = client.get(f"{base}&theme=unexpected_fee_t002", headers=headers).json()
    assert {r["complaint_id"] for r in themed["items"]} == {"READ-1001", "READ-1003"}


def test_complaint_detail_returns_full_narrative_themes_and_plans(seeded_read_client) -> None:
    """GET /complaints/{id} returns full narrative, theme scores, and response plan status."""
    client, headers = seeded_read_client
    resp = client.get("/complaints/READ-1001", headers=headers)
    assert resp.status_code == 200
    body = resp.json()

    assert body["complaint_id"] == "READ-1001"
    assert len(body["narrative"]) > 240
    assert "embedding" not in body
    assert {t["name"] for t in body["themes"]} == {
        "billing_dispute_t002",
        "unexpected_fee_t002",
    }
    assert len(body["response_plans"]) == 1
    assert body["response_plans"][0]["status"] == "draft"

    missing = client.get("/complaints/NO-SUCH-ID", headers=headers)
    assert missing.status_code == 404
