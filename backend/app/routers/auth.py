"""Authentication endpoints: POST /auth/token (login) and GET /auth/me (T005)."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import EnvironmentSettings, get_settings
from app.core.deps import get_current_user, get_db
from app.core.security import create_access_token, verify_password
from app.models.user import User
from app.schemas.auth import TokenResponse, UserPublic

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: EnvironmentSettings = Depends(get_settings),  # noqa: B008
) -> TokenResponse:
    """Verify email/password against bcrypt hash and return a signed bearer JWT."""
    normalized_email = form_data.username.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == normalized_email))

    # Same generic message for unknown email, wrong password, or inactive account.
    if (
        user is None
        or not user.is_active
        or not verify_password(form_data.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        subject=str(user.id),
        email=user.email,
        role=user.role,
        secret=settings.JWT_SECRET.get_secret_value(),
        expires_minutes=settings.JWT_EXPIRE_MINUTES,
    )
    return TokenResponse(
        access_token=token,
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
        user=UserPublic.model_validate(user),
    )


@router.get("/me", response_model=UserPublic)
def read_current_user(
    current_user: User = Depends(get_current_user),  # noqa: B008
) -> UserPublic:
    """Return the signed-in user's safe profile (never exposes password_hash)."""
    return UserPublic.model_validate(current_user)
