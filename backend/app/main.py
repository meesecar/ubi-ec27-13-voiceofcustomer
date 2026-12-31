"""FastAPI application entrypoint wiring middleware, errors, and routers (T007)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import parse_cors_origins
from app.core.errors import register_exception_handlers
from app.logging import RequestContextMiddleware, configure_logging
from app.routers.auth import router as auth_router
from app.routers.complaints import router as complaints_router
from app.routers.health import router as health_router
from app.routers.trends import router as trends_router


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    configure_logging()
    app = FastAPI(title="VoiceOfCustomer API", version="0.1.0")
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=parse_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(trends_router)
    app.include_router(complaints_router)
    return app


app = create_app()
