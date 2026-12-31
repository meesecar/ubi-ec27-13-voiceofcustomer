"""Offline tests for backend CORS configuration (T001)."""

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


@pytest.fixture()
def cors_client(monkeypatch: pytest.MonkeyPatch):
    """Build a fresh TestClient with explicit local environment settings."""
    monkeypatch.setenv("POSTGRES_USER", "voc")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_db_pw")
    monkeypatch.setenv("POSTGRES_DB", "voc_test")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://voc:test_db_pw@localhost/voc_test")
    monkeypatch.setenv("JWT_SECRET", "cors-test-secret")
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        yield client
    get_settings.cache_clear()


def test_cors_allows_configured_frontend_origin(cors_client: TestClient) -> None:
    """Browser preflight from allowed frontend origin must receive CORS allow headers."""
    resp = cors_client.options(
        "/trends",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "GET" in (resp.headers.get("access-control-allow-methods") or "")


def test_cors_blocks_unknown_origin(cors_client: TestClient) -> None:
    """Browser preflight from an unlisted origin must not receive allow-origin header."""
    resp = cors_client.options(
        "/trends",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.headers.get("access-control-allow-origin") is None
