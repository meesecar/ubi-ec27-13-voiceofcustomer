---

description: "Simple TDD task list for 005-auth (6 small steps)"
---

# Tasks: Login, JWT Tokens & Role Checks (`005-auth`)

**Input**: [spec.md](./spec.md), [plan.md](./plan.md)

**Packages needing approval**: `python-jose[cryptography]`, `python-multipart` (in `backend/`).

## Format: `[ID] [P?] [Story?] Description with file path [AUTH/AC tags]`

- [X] T001 Add approved packages `python-jose[cryptography]` and `python-multipart` to `backend/pyproject.toml` and lock `backend/uv.lock` via `uv add` `[AUTH-01, AUTH-04]`
- [X] T002 Write failing unit tests for `verify_password`, `create_access_token`, `decode_access_token` (valid, wrong secret/tampered, expired) in `backend/tests/test_security.py` `[AUTH-02, AUTH-04, AC-11]`
- [X] T003 [US1] Implement `backend/app/core/security.py` (`bcrypt` verify + HS256 JWT create/decode) and `backend/app/schemas/auth.py` until `T002` passes `[AUTH-01, AUTH-02, AUTH-04]`
- [X] T004 [US1, US2, US3] Write failing API tests in `backend/tests/test_auth.py` covering `POST /auth/token` (200 handler/approver, case-insensitive email, 401 wrong password/unknown/inactive), `GET /auth/me` (200, 401 missing/bad/expired/tampered token), `require_role("approver")` (403 handler, 200 approver), uniform error envelopes, and no secrets in logs `[AUTH-01..07, AC-11, AC-14]`
- [X] T005 [US1, US2, US3] Implement `backend/app/core/deps.py` (`get_db`, `get_current_user`, `require_role`) and `backend/app/routers/auth.py` (`POST /auth/token`, `GET /auth/me`), wire router in `backend/app/main.py` until `T004` passes `[AUTH-01..07, AC-11]`
- [X] T006 Update `docs/learning-log.md` (`JWT`, `401 vs 403`), run `ruff check .` + full `pytest --cov` (verify ≥ 60% coverage → **96.47%**), push `005-auth`, and verify CI green `[AUTH-07, AC-11, AC-14]`
