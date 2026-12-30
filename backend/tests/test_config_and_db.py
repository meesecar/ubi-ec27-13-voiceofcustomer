"""Offline unit tests for EnvironmentSettings and check_db() (T003)."""

from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.config import EnvironmentSettings
from app.db import check_db

VALID_ENV = {
    "POSTGRES_USER": "voc",
    "POSTGRES_PASSWORD": "super-secret-db-password",
    "POSTGRES_DB": "voc",
    "DATABASE_URL": "postgresql+psycopg://voc:super-secret-db-password@postgres:5432/voc",
    "JWT_SECRET": "super-secret-jwt-key",
    "JWT_EXPIRE_MINUTES": "60",
    "OLLAMA_BASE_URL": "http://host.docker.internal:11434",
    "LLM_MODEL": "llama3.2:3b",
    "EMBED_MODEL": "nomic-embed-text",
    "LLM_PROVIDER": "ollama",
    "VITE_API_BASE_URL": "http://localhost:8000",
    "CFPB_PRODUCTS": "Credit card,Mortgage,Checking or savings account",
}


def test_settings_load_valid_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """All documented environment variables load cleanly into EnvironmentSettings."""
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)

    settings = EnvironmentSettings(_env_file=None)

    assert settings.POSTGRES_USER == "voc"
    assert settings.POSTGRES_DB == "voc"
    assert settings.JWT_EXPIRE_MINUTES == 60
    assert settings.LLM_PROVIDER == "ollama"
    assert settings.EMBED_MODEL == "nomic-embed-text"
    assert settings.POSTGRES_PASSWORD.get_secret_value() == "super-secret-db-password"
    assert settings.JWT_SECRET.get_secret_value() == "super-secret-jwt-key"


@pytest.mark.parametrize(
    "missing_key",
    ["POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "DATABASE_URL"],
)
def test_settings_fail_when_required_var_missing(
    monkeypatch: pytest.MonkeyPatch,
    missing_key: str,
) -> None:
    """Missing required database settings raise ValidationError at startup."""
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv(missing_key, raising=False)

    with pytest.raises(ValidationError):
        EnvironmentSettings(_env_file=None)


@pytest.mark.parametrize("bad_minutes", ["not-a-number", "0", "-15"])
def test_settings_reject_invalid_jwt_expire_minutes(
    monkeypatch: pytest.MonkeyPatch,
    bad_minutes: str,
) -> None:
    """JWT_EXPIRE_MINUTES must be a positive integer."""
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", bad_minutes)

    with pytest.raises(ValidationError):
        EnvironmentSettings(_env_file=None)


def test_settings_repr_and_str_hide_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sensitive values must never leak via repr() or str()."""
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)

    settings = EnvironmentSettings(_env_file=None)
    rendered = f"{settings!r} {settings!s}"

    assert "super-secret-db-password" not in rendered
    assert "super-secret-jwt-key" not in rendered


def test_check_db_returns_true_on_select_one() -> None:
    """check_db() returns True when SELECT 1 succeeds against the engine."""
    mock_conn = MagicMock()
    mock_engine = MagicMock()
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    with patch("app.db.get_engine", return_value=mock_engine):
        assert check_db() is True

    mock_conn.execute.assert_called_once()


def test_check_db_returns_false_on_connection_error() -> None:
    """check_db() returns False instead of crashing when Postgres is unreachable."""
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = OperationalError("SELECT 1", {}, Exception("down"))

    with patch("app.db.get_engine", return_value=mock_engine):
        assert check_db() is False


def test_settings_seed_defaults_and_secret_masking(monkeypatch: pytest.MonkeyPatch) -> None:
    """Seed settings use safe local placeholders and never leak passwords in repr/str."""
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)
    for key in (
        "SEED_HANDLER_EMAIL",
        "SEED_HANDLER_PASSWORD",
        "SEED_APPROVER_EMAIL",
        "SEED_APPROVER_PASSWORD",
    ):
        monkeypatch.delenv(key, raising=False)

    defaults = EnvironmentSettings(_env_file=None)
    assert defaults.SEED_HANDLER_EMAIL == "handler@example.local"
    assert defaults.SEED_APPROVER_EMAIL == "approver@example.local"
    assert defaults.SEED_HANDLER_PASSWORD.get_secret_value() == "change_me_handler"
    assert defaults.SEED_APPROVER_PASSWORD.get_secret_value() == "change_me_approver"

    monkeypatch.setenv("SEED_HANDLER_PASSWORD", "ultra-secret-handler-pw")
    monkeypatch.setenv("SEED_APPROVER_PASSWORD", "ultra-secret-approver-pw")
    custom = EnvironmentSettings(_env_file=None)
    rendered = f"{custom!r} {custom!s}"
    assert "ultra-secret-handler-pw" not in rendered
    assert "ultra-secret-approver-pw" not in rendered

