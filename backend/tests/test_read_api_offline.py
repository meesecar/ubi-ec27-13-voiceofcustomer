"""Offline tests for 006-read-api: auth guards, validation, 404, and schema hygiene (T001)."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.config import EnvironmentSettings, get_settings
from app.core.security import create_access_token
from app.main import create_app


class _EmptySession:
    """Minimal Session stand-in that returns a signed-in handler user and empty complaint lookup."""

    def __init__(self, user: SimpleNamespace) -> None:
        self._user = user

    def scalar(self, stmt):  # type: ignore[no-untyped-def]
        sql = str(stmt).lower()
        if "from users" in sql:
            return self._user
        return None

    def execute(self, stmt):  # type: ignore[no-untyped-def]
        return SimpleNamespace(first=lambda: None, all=list)


@pytest.fixture()
def read_client(monkeypatch: pytest.MonkeyPatch):
    """Build a TestClient with a fake logged-in handler and dummy JWT secret."""
    from app.core.deps import get_db

    monkeypatch.setenv("POSTGRES_USER", "voc")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_db_pw")
    monkeypatch.setenv("POSTGRES_DB", "voc_test")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://voc:test_db_pw@localhost/voc_test")
    monkeypatch.setenv("JWT_SECRET", "test-only-jwt-secret-key")
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "60")
    get_settings.cache_clear()

    handler = SimpleNamespace(
        id=1,
        email="handler@example.local",
        full_name="Demo Handler",
        role="handler",
        is_active=True,
    )
    token = create_access_token(
        subject="1",
        email=handler.email,
        role=handler.role,
        secret="test-only-jwt-secret-key",
        expires_minutes=60,
    )
    app = create_app()
    app.dependency_overrides[get_db] = lambda: _EmptySession(handler)
    app.dependency_overrides[get_settings] = lambda: EnvironmentSettings(_env_file=None)

    with TestClient(app) as client:
        yield client, {"Authorization": f"Bearer {token}"}
    get_settings.cache_clear()


def test_read_endpoints_require_auth_401(read_client) -> None:
    """All three read endpoints must block unauthenticated callers with 401 [AC-11]."""
    client, _ = read_client
    for path in ("/trends", "/complaints", "/complaints/1001"):
        resp = client.get(path)
        assert resp.status_code == 401, f"Expected 401 for {path}, got {resp.status_code}"
        assert resp.headers.get("www-authenticate") == "Bearer"
        body = resp.json()
        assert body["error"]["code"] == "HTTP_401"
        assert body["error"]["request_id"]


def test_read_endpoints_reject_invalid_params_422(read_client) -> None:
    """Bad page bounds, top_issues bounds, or reversed dates return 422."""
    client, headers = read_client
    bad_paths = [
        "/complaints?page=0",
        "/complaints?page_size=0",
        "/complaints?page_size=101",
        "/complaints?date_from=2026-08-01&date_to=2026-07-01",
        "/trends?date_from=2026-08-01&date_to=2026-07-01",
        "/trends?top_issues=0",
        "/trends?top_issues=101",
    ]
    for path in bad_paths:
        resp = client.get(path, headers=headers)
        assert resp.status_code == 422, f"Expected 422 for {path}, got {resp.status_code}"


def test_complaint_detail_missing_returns_404_envelope(read_client) -> None:
    """Missing complaint ID returns 404 with uniform complaint-specific error envelope."""
    client, headers = read_client
    resp = client.get("/complaints/does-not-exist", headers=headers)
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "HTTP_404"
    assert "complaint" in body["error"]["message"].lower()
    assert "not found" in body["error"]["message"].lower()
    assert body["error"]["request_id"]


def test_narrative_preview_truncates_and_schema_omits_embedding() -> None:
    """List summary preview caps at 240 chars and schemas never expose embedding."""
    from app.schemas.read import ComplaintDetail, ComplaintSummary, make_narrative_preview

    assert make_narrative_preview(None) is None
    assert make_narrative_preview("   ") is None
    short = "Short story."
    assert make_narrative_preview(short) == short

    long_text = "A" * 300
    preview = make_narrative_preview(long_text)
    assert preview is not None
    assert len(preview) <= 240
    assert preview.endswith("...")

    assert "embedding" not in ComplaintSummary.model_fields
    assert "embedding" not in ComplaintDetail.model_fields
