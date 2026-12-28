# Learning Log — VoiceOfCustomer (`UBI-EC27-13`)

Two sentences per concept introduced while building this project: what it is, and where we used it.

| Date | Concept | What it is & where we used it |
|------|---------|-------------------------------|
| 2026-12-20 | `pyproject.toml` | Standard Python project manifest that declares the Python version, runtime/dev dependencies, and tool configs (`ruff`, `pytest`, `coverage`) in one place. We used it in `backend/pyproject.toml` to declare our backend stack (locked by `backend/uv.lock` once `uv lock` runs). |
| 2026-12-20 | `.dockerignore` | Tells Docker which local files (`.env`, `node_modules/`, `.venv/`, `.git/`) to skip when sending the build context into an image. We added `backend/.dockerignore` and `frontend/.dockerignore` to keep images small and prevent secrets from ever entering a container image. |
| 2026-12-25 | `SecretStr` | A Pydantic type that wraps sensitive strings so printing, logging, or `repr()` shows `**********` instead of the real value unless you explicitly call `.get_secret_value()`. We tested this contract in `backend/tests/test_config_and_db.py` for `POSTGRES_PASSWORD`, `DATABASE_URL`, and `JWT_SECRET`. |
| 2026-12-25 | `pydantic-settings` | A Pydantic extension whose `BaseSettings` class reads configuration from environment variables (or `.env`), converts types, and fails fast if required values are missing or invalid. We used it in `backend/app/config.py` to define `EnvironmentSettings` with typed defaults and `SecretStr` protection. |
| 2026-12-28 | `TestClient` & `conftest.py` | FastAPI's `TestClient` sends fake HTTP requests directly to your app in memory (no running server needed), and `conftest.py` shares reusable `pytest` fixtures like `client` across test files automatically. We used both in `backend/tests/conftest.py` and `backend/tests/test_health.py` to test `/health`, error envelopes, and logs offline. |
| 2026-12-28 | HTTP Middleware (`X-Request-ID`) | Middleware is a wrapper function that runs around every incoming request and outgoing response, ideal for cross-cutting tasks like timing, logging, and attaching a correlation ID. We added `RequestContextMiddleware` in `backend/app/logging.py` to stamp `X-Request-ID` on every call and emit one structured JSON log line to stdout. |
| 2026-12-28 | `APIRouter` | A FastAPI helper that groups related endpoints into their own module so `main.py` stays short and only plugs routers together with `app.include_router(...)`. We put `GET /health` in `backend/app/routers/health.py` and plugged it into `backend/app/main.py`. |
