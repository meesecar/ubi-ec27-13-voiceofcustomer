"""Offline contract tests for GET /health, errors, request IDs, and JSON logs (T005)."""

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import get_settings
from app.main import app, create_app


def test_health_returns_200_ok_when_db_reachable(client: TestClient) -> None:
    """GET /health returns 200 ok with ISO timestamp and X-Request-ID when DB is up."""
    with patch("app.routers.health.check_db", return_value=True):
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    datetime.fromisoformat(body["timestamp"].replace("Z", "+00:00"))
    # Generated correlation ID should be a valid UUID4 string.
    assert UUID(response.headers["X-Request-ID"]).version == 4


def test_health_returns_503_degraded_when_db_unavailable(client: TestClient) -> None:
    """GET /health returns 503 degraded when PostgreSQL is unreachable."""
    with patch("app.routers.health.check_db", return_value=False):
        response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "unavailable"
    datetime.fromisoformat(body["timestamp"].replace("Z", "+00:00"))
    assert response.headers["X-Request-ID"]


def test_health_echoes_caller_request_id(client: TestClient) -> None:
    """Caller-supplied X-Request-ID is echoed back on the response."""
    with patch("app.routers.health.check_db", return_value=True):
        response = client.get("/health", headers={"X-Request-ID": "demo-req-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "demo-req-123"


def test_uncaught_error_returns_500_envelope_without_secrets(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Unexpected exceptions return a safe 500 envelope, scrub logs, and log request_completed."""
    with patch(
        "app.routers.health.check_db",
        side_effect=RuntimeError("boom super-secret-db-password"),
    ):
        response = client.get("/health", headers={"X-Request-ID": "err-req-456"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "err-req-456"
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert body["error"]["message"]
    assert body["error"]["request_id"] == "err-req-456"
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text
    assert "super-secret-db-password" not in response.text

    captured = capsys.readouterr()
    assert "super-secret-db-password" not in captured.out
    assert "super-secret-db-password" not in captured.err

    json_lines = [json.loads(line) for line in captured.out.splitlines() if line.strip()]
    err_logs = [e for e in json_lines if e.get("event") == "unhandled_exception"]
    assert err_logs and err_logs[-1]["error_type"] == "RuntimeError"
    completed = [
        e
        for e in json_lines
        if e.get("event") == "request_completed" and e.get("request_id") == "err-req-456"
    ]
    assert completed, f"Expected request_completed log for 500 error, got: {captured.out!r}"
    assert completed[-1]["status_code"] == 500
    assert completed[-1]["method"] == "GET"
    assert completed[-1]["path"] == "/health"


def test_uncaught_error_not_reraised_to_server_middleware(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Uncaught errors are swallowed by middleware so Uvicorn never prints raw tracebacks."""
    strict_client = TestClient(app, raise_server_exceptions=True)
    with patch(
        "app.routers.health.check_db",
        side_effect=RuntimeError("boom super-secret-db-password"),
    ):
        response = strict_client.get("/health", headers={"X-Request-ID": "err-req-strict"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "err-req-strict"
    captured = capsys.readouterr()
    assert "super-secret-db-password" not in captured.out
    assert "super-secret-db-password" not in captured.err
    assert "Traceback" not in captured.err


def test_unknown_route_returns_uniform_404_envelope(client: TestClient) -> None:
    """HTTP errors follow the same ErrorResponse envelope as internal errors."""
    response = client.get("/does-not-exist", headers={"X-Request-ID": "miss-req-001"})

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "HTTP_404"
    assert body["error"]["message"]
    assert body["error"]["request_id"] == "miss-req-001"


def test_request_logs_are_json_with_request_id_and_no_secrets(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Each request writes a structured JSON line to stdout without leaking secrets."""
    with patch("app.routers.health.check_db", return_value=True):
        response = client.get(
            "/health",
            headers={
                "X-Request-ID": "log-req-789",
                "Authorization": "Bearer super-secret-token",
            },
        )

    assert response.status_code == 200
    captured = capsys.readouterr().out
    assert "super-secret-token" not in captured

    json_lines = [json.loads(line) for line in captured.splitlines() if line.strip()]
    matching = [entry for entry in json_lines if entry.get("request_id") == "log-req-789"]
    assert matching, f"Expected JSON log entry with request_id='log-req-789', got: {captured!r}"

    entry = matching[-1]
    assert "timestamp" in entry
    assert "level" in entry
    assert "event" in entry
    assert entry["method"] == "GET"
    assert entry["path"] == "/health"
    assert entry["status_code"] == 200
    assert isinstance(entry["duration_ms"], (int, float))


def test_docs_and_openapi_list_health_endpoint(client: TestClient) -> None:
    """Swagger UI at /docs loads and OpenAPI schema exposes GET /health."""
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "swagger" in docs_response.text.lower()

    schema_response = client.get("/openapi.json")
    assert schema_response.status_code == 200
    assert "/health" in schema_response.json()["paths"]


def test_startup_fails_fast_when_required_settings_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Lifespan startup validates settings and aborts if required DB env vars are missing."""
    monkeypatch.chdir(tmp_path)
    for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()
    try:
        with pytest.raises(ValidationError):
            with TestClient(create_app()):
                pass
    finally:
        get_settings.cache_clear()


def test_startup_succeeds_with_valid_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Lifespan startup completes cleanly when required env vars are configured."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("POSTGRES_USER", "voc")
    monkeypatch.setenv("POSTGRES_PASSWORD", "dummy-pw")
    monkeypatch.setenv("POSTGRES_DB", "voc")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://voc:dummy-pw@postgres:5432/voc")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as startup_client:
            assert startup_client.get("/docs").status_code == 200
    finally:
        get_settings.cache_clear()
