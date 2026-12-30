"""Tests for bcrypt password hashing and idempotent user-only seeding (T007 RED)."""

import os
from pathlib import Path
from urllib.parse import urlparse

import bcrypt
import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _require_test_url() -> str:
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres seed tests.")
    db_name = urlparse(raw).path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"Refusing destructive tests against database '{db_name}': name must end with '_test'."
        )
    return raw


def _make_cfg(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_hash_password_produces_verifiable_non_plaintext_bcrypt() -> None:
    """hash_password() returns a standard $2b$ bcrypt hash matching the input password."""
    from scripts.seed import hash_password

    pw = "local-demo-only-pw"
    hashed = hash_password(pw)

    assert hashed != pw
    assert hashed.startswith("$2b$")
    assert bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("utf-8")) is True
    assert bcrypt.checkpw(b"wrong-password", hashed.encode("utf-8")) is False


def test_seed_creates_two_users_only_and_is_idempotent(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Seeding creates handler+approver only (0 themes), skips on re-run, logs no secrets."""
    from scripts.seed import seed_users

    url = _require_test_url()
    monkeypatch.setenv("POSTGRES_USER", "voc")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_only")
    monkeypatch.setenv("POSTGRES_DB", "voc_test")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("SEED_HANDLER_EMAIL", "Handler@Example.Local")
    monkeypatch.setenv("SEED_HANDLER_PASSWORD", "super-secret-handler-pass")
    monkeypatch.setenv("SEED_APPROVER_EMAIL", "Approver@Example.Local")
    monkeypatch.setenv("SEED_APPROVER_PASSWORD", "super-secret-approver-pass")

    cfg = _make_cfg(url)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    engine = create_engine(url, pool_pre_ping=True)
    try:
        first = seed_users(engine=engine)
        assert first == {"created": 2, "skipped": 0}

        with engine.connect() as conn:
            users = conn.execute(
                text("SELECT email, role, password_hash FROM users ORDER BY role")
            ).all()
            themes_count = conn.execute(text("SELECT count(*) FROM themes")).scalar_one()

        assert len(users) == 2
        assert themes_count == 0
        assert users[0][0] == "approver@example.local"
        assert users[0][1] == "approver"
        assert users[0][2].startswith("$2b$")
        assert users[1][0] == "handler@example.local"
        assert users[1][1] == "handler"
        assert users[1][2].startswith("$2b$")

        original_hashes = {row[0]: row[2] for row in users}

        # Re-running with a different password must skip without duplicating or overwriting.
        monkeypatch.setenv("SEED_HANDLER_PASSWORD", "different-pass-ignored")
        second = seed_users(engine=engine)
        assert second == {"created": 0, "skipped": 2}

        with engine.connect() as conn:
            after_users = conn.execute(
                text("SELECT email, password_hash FROM users")
            ).all()
        assert len(after_users) == 2
        assert {row[0]: row[1] for row in after_users} == original_hashes

        out = capsys.readouterr().out
        assert "super-secret-handler-pass" not in out
        assert "super-secret-approver-pass" not in out
        assert "$2b$" not in out
    finally:
        engine.dispose()


def test_seed_fails_cleanly_when_schema_not_migrated() -> None:
    """Seeding before alembic upgrade head raises a clear actionable error."""
    from scripts.seed import SchemaNotInitializedError, seed_users

    url = _require_test_url()
    cfg = _make_cfg(url)
    command.downgrade(cfg, "base")

    engine = create_engine(url, pool_pre_ping=True)
    try:
        with pytest.raises(SchemaNotInitializedError, match="alembic upgrade head"):
            seed_users(engine=engine)
    finally:
        command.upgrade(cfg, "head")
        engine.dispose()
