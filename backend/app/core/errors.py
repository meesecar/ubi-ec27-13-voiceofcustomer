"""Uniform ErrorResponse schema and global FastAPI exception handlers (T006)."""

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.logging import REQUEST_ID_HEADER, get_request_id


class ErrorDetail(BaseModel):
    """Machine-readable error payload matching contracts/health-api.yaml."""

    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    """Top-level error envelope returned for HTTP, validation, and internal errors."""

    error: ErrorDetail


def _build_error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str,
) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorDetail(code=code, message=message, request_id=request_id)
    ).model_dump()
    return JSONResponse(
        status_code=status_code,
        content=payload,
        headers={REQUEST_ID_HEADER: request_id},
    )


def handle_unhandled_exception(
    request: Request,
    exc: Exception,
    request_id: str,
) -> JSONResponse:
    """Log exception type only and return a safe 500 ErrorResponse without secrets."""
    structlog.get_logger().error(
        "unhandled_exception",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        error_type=type(exc).__name__,
    )
    return _build_error_response(
        status_code=500,
        code="INTERNAL_ERROR",
        message="An unexpected error occurred.",
        request_id=request_id,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global handlers so all errors share the safe ErrorResponse shape."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        request_id = get_request_id(request)
        return _build_error_response(
            status_code=exc.status_code,
            code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            request_id=request_id,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        request_id = get_request_id(request)
        return _build_error_response(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            request_id=request_id,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        return handle_unhandled_exception(request, exc, get_request_id(request))
