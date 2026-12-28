"""Health check endpoint reporting service and database readiness (T007)."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.db import check_db

router = APIRouter(tags=["health"])


class ServiceHealthStatus(BaseModel):
    """Health check response payload matching contracts/health-api.yaml."""

    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    timestamp: str


@router.get(
    "/health",
    response_model=ServiceHealthStatus,
    responses={503: {"model": ServiceHealthStatus, "description": "PostgreSQL is unreachable."}},
)
def get_health() -> JSONResponse:
    """Probe PostgreSQL with SELECT 1 and return 200 ok or 503 degraded."""
    db_ok = check_db()
    timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    payload = ServiceHealthStatus(
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "unavailable",
        timestamp=timestamp,
    )
    return JSONResponse(
        status_code=200 if db_ok else 503,
        content=payload.model_dump(),
    )
