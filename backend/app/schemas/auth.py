"""Safe public user and JWT login response schemas (never expose password_hash) (T003)."""

from pydantic import BaseModel, ConfigDict


class UserPublic(BaseModel):
    """Safe user profile returned by /auth/token and /auth/me."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class TokenResponse(BaseModel):
    """JWT bearer token response returned by POST /auth/token."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic
