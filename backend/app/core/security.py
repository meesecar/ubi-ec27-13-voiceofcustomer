"""Password verification (bcrypt) and HS256 JWT helpers (T003)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
from jose import JWTError, jwt

ALGORITHM = "HS256"


class InvalidTokenError(ValueError):
    """Raised when a JWT is malformed, tampered with, signed wrongly, or expired."""


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Safely verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def create_access_token(
    subject: str,
    email: str,
    role: str,
    secret: str,
    expires_minutes: int = 60,
) -> str:
    """Create a signed HS256 JWT carrying user ID (sub), email, role, and expiry."""
    expire_at = datetime.now(UTC) + timedelta(minutes=expires_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "email": email,
        "role": role,
        "exp": expire_at,
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_access_token(token: str, secret: str) -> dict[str, Any]:
    """Verify signature + expiry and return claims, or raise InvalidTokenError."""
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise InvalidTokenError("Invalid or expired authentication token.") from exc

    if not payload.get("sub"):
        raise InvalidTokenError("Token is missing subject claim.")
    return payload
