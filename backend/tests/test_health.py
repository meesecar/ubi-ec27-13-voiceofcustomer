"""Offline contract tests for GET /health, errors, request IDs, and JSON logs (T005)."""

import json
from datetime import datetime
from unittest.mock import patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient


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


def test_uncaught_error_returns_500_envelope_without_secrets(client: TestClient) -> None:
    """Unexpected exceptions return a safe 500 ErrorResponse with no stack trace or secrets."""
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
