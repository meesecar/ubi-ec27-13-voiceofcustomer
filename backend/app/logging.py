"""Structured JSON logging and X-Request-ID correlation middleware (T006)."""

import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_ID_HEADER = "X-Request-ID"


def configure_logging() -> None:
    """Configure structlog to emit JSON lines to stdout with ISO UTC timestamps."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        # Use dynamic sys.stdout lookup (file=None) so pytest capsys can capture logs.
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


def get_request_id(request: Request) -> str:
    """Return the request's correlation ID, generating a UUID4 if none exists yet."""
    existing = getattr(request.state, "request_id", None)
    if existing:
        return str(existing)
    return request.headers.get(REQUEST_ID_HEADER) or str(uuid4())


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID to every request/response and emit one JSON completion log."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid4())
        request.state.request_id = request_id

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        logger = structlog.get_logger()
        started = time.perf_counter()

        try:
            try:
                response = await call_next(request)
            except Exception as exc:
                # Handle here so exceptions never escape to ServerErrorMiddleware/Uvicorn
                # (which would print the raw traceback and any secrets in str(exc)).
                from app.core.errors import handle_unhandled_exception

                response = handle_unhandled_exception(request, exc, request_id)
            response.headers[REQUEST_ID_HEADER] = request_id
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            # Log path only (no headers or query params) so secrets never reach stdout.
            logger.info(
                "request_completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
            )
            return response
        finally:
            structlog.contextvars.clear_contextvars()
