# Feature Specification: Login, JWT Tokens & Role Checks (`005-auth`)

**Feature Branch**: `005-auth`

**Created**: 2026-12-30

**Status**: Approved *(IDs use `AUTH-01..07` to avoid colliding with `FR-M01..M07`)*

**Input**: User description: "Feature 005-auth from AGENTS.md §7: JWT login, roles handler/approver; 401 and 403 tests pass (AC-11)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sign In and Receive a Signed Token (Priority: P1)

A complaint handler (`handler`) or team lead (`approver`) enters their email and password at `POST /auth/token`. If the email exists (case-insensitive), the account is active, and the password matches the stored `bcrypt` hash, the backend hands back a signed JWT access token (`bearer`) with an expiration time and basic user info (`email`, `full_name`, `role`). Wrong passwords, unknown emails, and disabled accounts all get a generic `401 Unauthorized` message so attackers can't guess which emails exist.

**Why this priority**: Every protected endpoint (`trends`, `complaints`, `chat`, `draft`, `approve`) depends on knowing who is calling.

**Independent Test**: Seed a `handler` and `approver` user, call `POST /auth/token` with valid and invalid credentials, and verify `200` + valid JWT for real accounts and `401` for wrong email/password/inactive accounts.

### User Story 2 - Block Unauthenticated Callers (`401`) (Priority: P1)

When someone calls a protected endpoint (like `GET /auth/me`) without a token, or with a broken, tampered, or expired token, the backend immediately blocks the request with `401 Unauthorized` using our uniform error JSON envelope (no stack trace, no secret leaked).

**Why this priority**: Proves the first half of **`AC-11`** (`401` tests pass).

### User Story 3 - Enforce Roles (`403`) (Priority: P1)

We provide a reusable role-checking guard (`require_role("approver")`). A signed-in `handler` calling an approver-only route gets `403 Forbidden` (they are logged in, just not allowed). A signed-in `approver` gets `200 OK`.

**Why this priority**: Proves the second half of **`AC-11`** (`403` tests pass) and prepares the approval gate in `010-approval`.

## Requirements

- **AUTH-01**: `POST /auth/token` accepts standard OAuth2 username/password form data (`username` = email, case-insensitive) and returns `{access_token, token_type: "bearer", expires_in, user: {id, email, full_name, role}}`.
- **AUTH-02**: Passwords are checked against `users.password_hash` using `bcrypt`; never log or return plaintext passwords or hashes.
- **AUTH-03**: Invalid email, wrong password, or inactive account (`is_active = false`) all return `401` with a uniform generic error envelope.
- **AUTH-04**: JWTs are signed with `HS256` using `JWT_SECRET` from `EnvironmentSettings` and expire after `JWT_EXPIRE_MINUTES`.
- **AUTH-05**: `get_current_user` returns `401` when the token is missing, malformed, tampered, expired, or points to a missing/inactive user.
- **AUTH-06**: `require_role(*allowed_roles)` returns `403` when the authenticated user's role is not allowed.
- **AUTH-07**: Expose `GET /auth/me` (protected, returns safe user profile) plus automated offline tests (and `voc_test` DB integration tests) proving `200`, `401`, and `403` paths (`AC-11`), keeping backend coverage ≥ 60%.

## Success Criteria

- **SC-001**: Valid `handler` and `approver` logins return signed JWTs matching `JWT_EXPIRE_MINUTES`.
- **SC-002**: Missing, bad, expired, and tampered tokens return `401` (`AC-11`).
- **SC-003**: A `handler` hitting an `approver`-only guard returns `403`, while an `approver` returns `200` (`AC-11`).
- **SC-004**: `0` passwords, hashes, or `JWT_SECRET` values appear in responses or JSON logs (`AC-14`).
- **SC-005**: Backend line coverage remains ≥ 60%.
