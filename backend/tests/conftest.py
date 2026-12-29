"""Shared pytest fixtures for backend API tests (T005)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """Return a TestClient that surfaces 500 JSON responses instead of crashing tests."""
    return TestClient(app, raise_server_exceptions=False)
