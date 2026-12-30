"""Offline API tests for JWT login, 401 checks, 403 role checks, and secret hygiene (T004)."""

from types import SimpleNamespace

import bcrypt
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.config import EnvironmentSettings, get_settings
from app.core.security import create_access_token
from app.main import create_app


def _make_user(
    user_id: int,
    email: str,
    password: str,
    role: str,
    is_active: bool = True,
) -> SimpleNamespace:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    return SimpleNamespace(
        id=user_id,
        email=email,
        full_name=f"Demo {role.title()}",
        password_hash=hashed,
        role=role,
        is_active=is_active,
    )


class _FakeQuerySession:
    """Minimal SQLAlchemy Session stand-in returning seeded users by email or id."""

    def __init__(self, users: list[SimpleNamespace]) -> None:
        self._users = users

    def scalar(self, stmt):  # type: ignore[no-untyped-def]
        compiled = stmt.compile()
        params = compiled.params
        for value in params.values():
            if isinstance(value, str):
                for user in self._users:
                    if user.email.lower() == value.lower():
                        return user
            if isinstance(value, int):
                for user in self._users:
                    if user.id == value:
                        return user
        return None


@pytest.fixture()
def auth_client(monkeypatch: pytest.MonkeyPatch):
    """Build a TestClient with fake users, dummy JWT secret, and an approver-only test route."""
    from app.core.deps import get_db, require_role

    monkeypatch.setenv("POSTGRES_USER", "voc")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_db_pw")
    monkeypatch.setenv("POSTGRES_DB", "voc_test")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://voc:test_db_pw@localhost/voc_test")
    monkeypatch.setenv("JWT_SECRET", "test-only-jwt-secret-key")
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "60")
    get_settings.cache_clear()

    users = [
        _make_user(1, "handler@example.local", "handler-pass", "handler", is_active=True),
        _make_user(2, "approver@example.local", "approver-pass", "approver", is_active=True),
        _make_user(3, "disabled@example.local", "disabled-pass", "handler", is_active=False),
    ]
    fake_db = _FakeQuerySession(users)

    app = create_app()
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[get_settings] = lambda: EnvironmentSettings(_env_file=None)

    @app.get("/_test/approver-only")
    def approver_only(user=Depends(require_role("approver"))):  # noqa: B008
        return {"ok": True, "role": user.role}

    with TestClient(app) as client:
        yield client
    get_settings.cache_clear()


def _login(client: TestClient, username: str, password: str):
    return client.post(
        "/auth/token",
        data={"username": username, "password": password},
    )


def test_login_succeeds_for_handler_and_approver_case_insensitive(auth_client: TestClient) -> None:
    """Valid logins return bearer JWT + safe user profile (no password_hash)."""
    resp = _login(auth_client, "HANDLER@EXAMPLE.LOCAL", "handler-pass")
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600
    assert body["user"]["email"] == "handler@example.local"
    assert body["user"]["role"] == "handler"
    assert "password_hash" not in body["user"]
    assert "handler-pass" not in resp.text

    approver = _login(auth_client, "approver@example.local", "approver-pass")
    assert approver.status_code == 200
    assert approver.json()["user"]["role"] == "approver"


def test_login_returns_401_for_wrong_password_unknown_or_inactive(auth_client: TestClient) -> None:
    """Invalid credentials and disabled users all return uniform 401 envelope."""
    for email, pw in [
        ("handler@example.local", "wrong-password"),
        ("nobody@example.local", "handler-pass"),
        ("disabled@example.local", "disabled-pass"),
    ]:
        resp = _login(auth_client, email, pw)
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"
        body = resp.json()
        assert body["error"]["code"] == "HTTP_401"
        assert "request_id" in body["error"]


def test_me_and_protected_route_return_401_without_valid_token(auth_client: TestClient) -> None:
    """Missing, broken, tampered, and expired tokens all get 401."""
    assert auth_client.get("/auth/me").status_code == 401
    assert (
        auth_client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code
        == 401
    )

    expired = create_access_token(
        subject="1",
        email="handler@example.local",
        role="handler",
        secret="test-only-jwt-secret-key",
        expires_minutes=-10,
    )
    assert (
        auth_client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code
        == 401
    )

    disabled_tok = create_access_token(
        subject="3",
        email="disabled@example.local",
        role="handler",
        secret="test-only-jwt-secret-key",
        expires_minutes=60,
    )
    assert (
        auth_client.get("/auth/me", headers={"Authorization": f"Bearer {disabled_tok}"}).status_code
        == 401
    )


def test_me_returns_profile_and_role_guard_enforces_403(
    auth_client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Handler gets 403 on approver-only route; approver gets 200; logs contain no secrets."""
    handler_token = _login(auth_client, "handler@example.local", "handler-pass").json()[
        "access_token"
    ]
    approver_token = _login(auth_client, "approver@example.local", "approver-pass").json()[
        "access_token"
    ]

    me = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {handler_token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "handler@example.local"
    assert "password_hash" not in me.json()

    forbidden = auth_client.get(
        "/_test/approver-only", headers={"Authorization": f"Bearer {handler_token}"}
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "HTTP_403"

    allowed = auth_client.get(
        "/_test/approver-only", headers={"Authorization": f"Bearer {approver_token}"}
    )
    assert allowed.status_code == 200
    assert allowed.json() == {"ok": True, "role": "approver"}

    logs = capsys.readouterr().out
    assert "handler-pass" not in logs
    assert "approver-pass" not in logs
    assert "test-only-jwt-secret-key" not in logs
    assert "$2b$" not in logs
