# Contracts: Migrations, Seed CLI & Environment Settings (`002-schema`)

**Feature**: `002-schema` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

`002-schema` exposes no new HTTP endpoints; its public contracts are the **migration CLI**, the **idempotent seed CLI**, **new environment settings**, and **database integrity guarantees** consumed by `003-pipeline` through `010-approval`.

---

## 1. Environment Variables (additions to `.env.example` & `EnvironmentSettings`)

All values in `.env.example` are **placeholder local-only values** (`AC-14`). Password fields are wrapped in Pydantic `SecretStr` and MUST never be logged or printed.

| Variable | Type | Default in `EnvironmentSettings` | Placeholder in `.env.example` | Notes |
|----------|------|----------------------------------|-------------------------------|-------|
| `SEED_HANDLER_EMAIL` | `str` | `handler@example.local` | `handler@example.local` | Normalized to lowercase before lookup/insert |
| `SEED_HANDLER_PASSWORD` | `SecretStr` | `SecretStr("change_me_handler")` | `change_me_handler` | Hashed with bcrypt before saving |
| `SEED_APPROVER_EMAIL` | `str` | `approver@example.local` | `approver@example.local` | Normalized to lowercase before lookup/insert |
| `SEED_APPROVER_PASSWORD` | `SecretStr` | `SecretStr("change_me_approver")` | `change_me_approver` | Hashed with bcrypt before saving |

---

## 2. Migration Contract (`alembic`)

- **Working directory**: `backend/` (or inside `backend` container at `/app`).
- **Config file**: `backend/alembic.ini` — MUST NOT contain database credentials; `backend/alembic/env.py` reads `DATABASE_URL` via `app.config.get_settings().DATABASE_URL.get_secret_value()`.
- **Initial revision**: `backend/alembic/versions/0001_initial.py` (`revision = "0001_initial"`, `down_revision = None`).

| Command | Expected Result |
|---------|-----------------|
| `alembic upgrade head` (empty DB) | Enables `pgvector`, creates all 9 tables, constraints, indexes, and `trg_audit_log_append_only`. Exit code `0`. |
| `alembic upgrade head` (already at head) | Clean no-op, zero errors, zero data loss. Exit code `0`. |
| `alembic downgrade base` | Drops trigger, function, all 9 tables cleanly (keeps `vector` extension intact so shared Postgres DBs stay safe). Exit code `0`. |
| `alembic upgrade head` (after downgrade) | Recreates exact schema cleanly with zero leftover artifacts. Exit code `0`. |

---

## 3. Seed CLI Contract (`backend/scripts/seed.py`)

- **Invocation**:
  - Local: `cd backend && uv run python -m scripts.seed`
  - Docker Compose: `docker compose exec backend python -m scripts.seed`
  - Makefile target: `make seed`
- **Scope (`Q3 → B`)**: Seeds **only** the two demo user accounts (`handler`, `approver`). Does **not** seed `themes`.
- **Idempotency**: Matches existing rows by `lower(email)`.
  - Missing account → inserts row with normalized lowercase email, role (`handler` or `approver`), `is_active = True`, bcrypt `password_hash`, logs structured event with `action="created"`, `email`, `role`.
  - Existing account → skips without modifying password or creating duplicates, logs `action="skipped"`, `email`, `role`.
- **Secret Safety**: Output and logs MUST NEVER contain plaintext passwords or password hashes.
- **Precondition Failure**: If the `users` table does not exist (migrations not run), exits with non-zero status and prints/logs clear message: `"Database schema is not initialized. Run 'alembic upgrade head' first."`

---

## 4. Database Integrity Guarantees (verified by `test_schema.py`)

| Rule | Target | Violation Outcome |
|------|--------|-------------------|
| Unique natural key | `complaints.complaint_id` | `IntegrityError` |
| Unique theme name | `themes.name` | `IntegrityError` |
| Unique complaint-theme pair | `complaint_themes(complaint_id, theme_id)` | `IntegrityError` |
| Case-insensitive unique email | `users(lower(email))` | `IntegrityError` |
| Unique doc chunk position | `doc_chunks(doc_source, chunk_index)` | `IntegrityError` |
| Allowed user roles | `users.role IN ('handler', 'approver')` | `IntegrityError` |
| Allowed plan statuses + default | `response_plans.status IN ('draft', 'ready_to_send', 'rejected')`, default `'draft'` | `IntegrityError` |
| Decision timestamp consistency | `draft` ⇒ `decided_at IS NULL`; `ready_to_send`/`rejected` ⇒ `decided_at IS NOT NULL` | `IntegrityError` |
| Confidence score bounds | `complaint_themes.confidence BETWEEN 0.0 AND 1.0` | `IntegrityError` |
| Tagging method allowlist | `complaint_themes.method IN ('keyword', 'llm', 'manual')` | `IntegrityError` |
| Agent run step bounds | `agent_runs.step_count BETWEEN 0 AND 8` | `IntegrityError` |
| Vector nullability | `doc_chunks.embedding NOT NULL`; `complaints.embedding NULL` allowed | `IntegrityError` on NULL chunk embedding |
| Foreign keys enforced | `complaint_themes`, `response_plans`, `agent_runs`, `audit_log` | `IntegrityError` on orphan ref |
| Audit immutability | `UPDATE` or `DELETE` on `audit_log` | DB trigger exception (`audit_log is append-only`) |

---

## 5. `Makefile` Contract Update

| Target | Command |
|--------|---------|
| `migrate` | `docker compose exec backend alembic upgrade head` |
| `seed` | `docker compose exec backend python -m scripts.seed` |
