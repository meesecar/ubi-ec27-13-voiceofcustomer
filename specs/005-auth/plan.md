# Implementation Plan: Login, JWT Tokens & Role Checks (`005-auth`)

**Branch**: `005-auth` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## Summary

Add authentication and role guards to `backend/`:
- **Dependencies** *(already deferred for `005-auth` in `backend/pyproject.toml` — approval requested before `uv add`)*:
  - `python-jose[cryptography]` — sign and verify JWT tokens.
  - `python-multipart` — let FastAPI read login form data (`OAuth2PasswordRequestForm`) so Swagger's built-in **Authorize** button works cleanly.
- **Files**:
  - `backend/app/core/security.py` — `verify_password()` (`bcrypt`), `create_access_token()`, `decode_access_token()` (`HS256`).
  - `backend/app/core/deps.py` — `get_db()` session dependency, `get_current_user()` (`401`), `require_role(*roles)` (`403`).
  - `backend/app/schemas/auth.py` — Pydantic v2 `UserPublic` and `TokenResponse` (never includes `password_hash`).
  - `backend/app/routers/auth.py` — `POST /auth/token` and `GET /auth/me`, wired into `backend/app/main.py`.
  - `backend/tests/test_auth.py` — full `200`, `401` (bad password, unknown email, inactive user, missing/bad/expired/tampered token), `403` (handler hitting approver-only route), and Swagger `/docs` check.
- **Uniform error envelope**: Ensure `HTTPException` (`401`/`403`) returns our existing `ErrorResponse` JSON format (`backend/app/core/errors.py`) cleanly without leaking secrets.

## Notes
- Check `main` `backend/app/db.py` `get_session_factory()` so `get_db()` yields a real SQLAlchemy `Session` and closes it cleanly in `finally:`.
- Also add a tiny `HTTP` check in `test_auth.py` using a test-only route protected by `require_role("approver")` so we prove **`403` for `handler`** and **`200` for `approver`** directly before `010-approval` exists (`AC-11`).
