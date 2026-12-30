"""FastAPI dependencies for DB sessions, JWT auth (401), and role checks (403) (T005)."""

from collections.abc import Callable, Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import EnvironmentSettings, get_settings
from app.core.security import InvalidTokenError, decode_access_token
from app.db import get_session_factory
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy Session per request and always close it cleanly."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def _unauthorized(message: str = "Could not validate credentials.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),  # noqa: B008
    settings: EnvironmentSettings = Depends(get_settings),  # noqa: B008
) -> User:
    """Decode bearer JWT and load the active User row (401 on any failure)."""
    if not token:
        raise _unauthorized("Authentication required.")

    try:
        payload = decode_access_token(
            token=token,
            secret=settings.JWT_SECRET.get_secret_value(),
        )
        user_id = int(str(payload["sub"]))
    except (InvalidTokenError, ValueError) as exc:
        raise _unauthorized("Invalid or expired token.") from exc

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise _unauthorized("User account is unavailable.")
    return user


def require_role(*allowed_roles: str) -> Callable[..., User]:
    """Build a dependency returning 403 when the logged-in user lacks an allowed role."""

    def _checker(user: User = Depends(get_current_user)) -> User:  # noqa: B008
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action.",
            )
        return user

    return _checker
