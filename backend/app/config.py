"""Application configuration loaded from environment variables (T004)."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class EnvironmentSettings(BaseSettings):
    """Typed, secret-safe settings matching .env.example and data-model.md §4."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    POSTGRES_USER: str
    POSTGRES_PASSWORD: SecretStr
    POSTGRES_DB: str
    DATABASE_URL: SecretStr

    JWT_SECRET: SecretStr = SecretStr("change_me")
    JWT_EXPIRE_MINUTES: int = Field(default=60, gt=0)

    OLLAMA_BASE_URL: str = "http://host.docker.internal:11434"
    LLM_MODEL: str = "llama3.2:3b"
    EMBED_MODEL: str = "nomic-embed-text"
    LLM_PROVIDER: str = "ollama"

    VITE_API_BASE_URL: str = "http://localhost:8000"
    CFPB_PRODUCTS: str = "Credit card,Mortgage,Checking or savings account"

    SEED_HANDLER_EMAIL: str = "handler@example.local"
    SEED_HANDLER_PASSWORD: SecretStr = SecretStr("change_me_handler")
    SEED_APPROVER_EMAIL: str = "approver@example.local"
    SEED_APPROVER_PASSWORD: SecretStr = SecretStr("change_me_approver")


@lru_cache
def get_settings() -> EnvironmentSettings:
    """Return a cached EnvironmentSettings instance (lazy so imports stay offline-safe)."""
    return EnvironmentSettings()
