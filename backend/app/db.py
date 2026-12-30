"""SQLAlchemy 2 engine, session factory, and lightweight DB readiness probe (T004)."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

DB_CONNECT_TIMEOUT_SECONDS = 2


@lru_cache
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine lazily from EnvironmentSettings."""
    database_url = get_settings().DATABASE_URL.get_secret_value()
    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": DB_CONNECT_TIMEOUT_SECONDS},
    )


def get_session_factory() -> sessionmaker[Session]:
    """Return a session factory bound to the configured SQLAlchemy engine."""
    return sessionmaker(bind=get_engine(), autocommit=False, autoflush=False)


def check_db() -> bool:
    """Return True if PostgreSQL answers SELECT 1, or False on any SQLAlchemy error."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
