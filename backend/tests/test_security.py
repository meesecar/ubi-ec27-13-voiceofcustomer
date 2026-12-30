"""Offline unit tests for bcrypt password verification and HS256 JWT helpers (T002)."""

import bcrypt
import pytest


def test_verify_password_matches_valid_and_rejects_wrong_password() -> None:
    """verify_password() accepts the real password and rejects wrong/empty ones."""
    from app.core.security import verify_password

    hashed = bcrypt.hashpw(b"my-local-pass", bcrypt.gensalt()).decode("utf-8")

    assert verify_password("my-local-pass", hashed) is True
    assert verify_password("wrong-pass", hashed) is False
    assert verify_password("", hashed) is False


def test_create_and_decode_access_token_round_trip() -> None:
    """A newly created JWT decodes back to the exact subject, email, and role."""
    from app.core.security import create_access_token, decode_access_token

    token = create_access_token(
        subject="7",
        email="handler@example.local",
        role="handler",
        secret="unit-test-secret",
        expires_minutes=60,
    )
    payload = decode_access_token(token, secret="unit-test-secret")

    assert payload["sub"] == "7"
    assert payload["email"] == "handler@example.local"
    assert payload["role"] == "handler"
    assert "exp" in payload


def test_decode_rejects_wrong_secret_tampered_and_expired_tokens() -> None:
    """Tampered, wrong-secret, malformed, and expired tokens all raise InvalidTokenError."""
    from app.core.security import (
        InvalidTokenError,
        create_access_token,
        decode_access_token,
    )

    token = create_access_token(
        subject="1",
        email="approver@example.local",
        role="approver",
        secret="real-secret",
        expires_minutes=60,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret="wrong-secret")

    tampered = token[:-2] + ("AA" if not token.endswith("AA") else "BB")
    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered, secret="real-secret")

    with pytest.raises(InvalidTokenError):
        decode_access_token("not.a.real.jwt", secret="real-secret")

    expired = create_access_token(
        subject="1",
        email="approver@example.local",
        role="approver",
        secret="real-secret",
        expires_minutes=-5,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(expired, secret="real-secret")
