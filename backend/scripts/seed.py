"""Idempotent CLI script seeding only the two demo user accounts (handler, approver)."""

import json
import sys

import bcrypt
from sqlalchemy import Engine, func, inspect, select
from sqlalchemy.orm import Session

from app.config import EnvironmentSettings
from app.db import get_engine
from app.models.user import User


class SchemaNotInitializedError(RuntimeError):
    """Raised when seeding runs before Alembic migrations create the users table."""


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt and return the UTF-8 $2b$ string."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _emit(email: str, role: str, action: str) -> None:
    """Emit a secret-free structured JSON line describing the seed outcome."""
    print(json.dumps({"event": "seed_user", "email": email, "role": role, "action": action}))


def seed_users(
    engine: Engine | None = None,
    settings: EnvironmentSettings | None = None,
) -> dict[str, int]:
    """Create demo handler and approver accounts if absent; skip existing rows cleanly."""
    target_engine = engine if engine is not None else get_engine()
    if not inspect(target_engine).has_table("users"):
        raise SchemaNotInitializedError(
            "Database schema is not initialized. Run 'alembic upgrade head' first."
        )

    cfg = settings if settings is not None else EnvironmentSettings()
    accounts = [
        (
            cfg.SEED_HANDLER_EMAIL.strip().lower(),
            "Demo Handler",
            cfg.SEED_HANDLER_PASSWORD.get_secret_value(),
            "handler",
        ),
        (
            cfg.SEED_APPROVER_EMAIL.strip().lower(),
            "Demo Approver",
            cfg.SEED_APPROVER_PASSWORD.get_secret_value(),
            "approver",
        ),
    ]

    counts = {"created": 0, "skipped": 0}
    with Session(target_engine) as session:
        for email, full_name, password, role in accounts:
            exists = session.scalar(
                select(User.id).where(func.lower(User.email) == email).limit(1)
            )
            if exists is not None:
                counts["skipped"] += 1
                _emit(email=email, role=role, action="skipped")
                continue

            session.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
            )
            counts["created"] += 1
            _emit(email=email, role=role, action="created")
        session.commit()
    return counts


def main() -> int:
    """CLI entrypoint for `python -m scripts.seed`."""
    try:
        seed_users()
    except SchemaNotInitializedError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
