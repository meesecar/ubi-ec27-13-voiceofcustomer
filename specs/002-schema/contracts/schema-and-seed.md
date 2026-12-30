# Contracts: Migrations, Seed CLI & Environment Settings (`002-schema`)

**Feature**: `002-schema` | **Date**: 2026-12-30 *(updated after design review)* | **Spec**: [spec.md](./spec.md)

---

## 1. Environment Variables (in `.env.example` & `EnvironmentSettings`)

| Variable | Type | Default in `EnvironmentSettings` | Placeholder in `.env.example` | Notes |
|----------|------|----------------------------------|-------------------------------|-------|
| `SEED_HANDLER_EMAIL` | `str` | `handler@example.local` | `handler@example.local` | Normalized lowercase |
| `SEED_HANDLER_PASSWORD` | `SecretStr` | `SecretStr("change_me_handler")` | `change_me_handler` | Hashed with `bcrypt` |
| `SEED_APPROVER_EMAIL` | `str` | `approver@example.local` | `approver@example.local` | Normalized lowercase |
| `SEED_APPROVER_PASSWORD` | `SecretStr` | `SecretStr("change_me_approver")` | `change_me_approver` | Hashed with `bcrypt` |
| `TEST_DATABASE_URL` | `str` (tests only) | *(none — required for DB tests)* | *(not in `.env`)* | **Must end in `_test`** (e.g. `voc_test`); tests never fall back to `DATABASE_URL` |

---

## 2. Migration Contract (`alembic`)

- `backend/alembic.ini` contains **zero** credentials or DB URLs.
- `backend/alembic/env.py` honors `config.get_main_option("sqlalchemy.url")` when set programmatically by tests; otherwise reads `EnvironmentSettings.DATABASE_URL`.
- Initial revision: `backend/alembic/versions/0001_initial.py` (`revision = "0001_initial"`, `down_revision = None`).

| Command | Expected Result |
|---------|-----------------|
| `alembic upgrade head` (empty DB) | Enables `pgvector`, creates 9 tables, constraints, indexes, `trg_audit_log_append_only`, `trg_audit_log_no_truncate`, and `trg_response_plans_freeze_decided`. Exit `0`. |
| `alembic upgrade head` (already at head) | Clean no-op, exit `0`. |
| `alembic downgrade base` | Drops all 3 triggers, 2 trigger functions, and 9 tables cleanly (keeps `vector` extension). Exit `0`. |
| `alembic check` | Reports zero model/migration drift (after accounting for any explicitly excluded custom PG expressions). |

---

## 3. Seed CLI Contract (`backend/scripts/seed.py`)

- Local: `cd backend && uv run python -m scripts.seed`
- Docker Compose: `docker compose exec backend python -m scripts.seed`
- Makefile: `make seed`
- Seeds **only** `handler` and `approver` demo accounts (`Q3 → B`, `themes` count stays `0`).
- Matches existing accounts by `lower(email)`: inserts missing with `$2b$` bcrypt hash (`action="created"`), skips existing without overwriting password (`action="skipped"`).
- Never logs or prints passwords or hashes.
- Fails non-zero with clear message if `users` table does not exist.

---

## 4. Database Integrity Guarantees (verified by `test_schema.py` against `*_test` DB)

| Rule | Target | Violation Outcome |
|------|--------|-------------------|
| Unique natural key | `complaints.complaint_id` | `IntegrityError` |
| Long territory name | `complaints.state = 'UNITED STATES MINOR OUTLYING ISLANDS'` | **Succeeds** (`VARCHAR(64)`) |
| Unique theme name | `themes.name` | `IntegrityError` |
| Unique complaint-theme pair | `complaint_themes(complaint_id, theme_id)` | `IntegrityError` |
| Case-insensitive unique email | `users(lower(email))` | `IntegrityError` |
| Unique doc chunk position | `doc_chunks(doc_source, chunk_index)` | `IntegrityError` |
| Allowed user roles | `users.role IN ('handler', 'approver')` | `IntegrityError` |
| Allowed plan statuses + default | `response_plans.status IN ('draft', 'ready_to_send', 'rejected')`, default `'draft'` | `IntegrityError` |
| Decision consistency | `draft` ⇒ `decided_at IS NULL AND reviewed_by IS NULL`; decided ⇒ both `NOT NULL` | `IntegrityError` |
| Frozen decided plans | `UPDATE` or `DELETE` on `response_plans` where `status IN ('ready_to_send', 'rejected')` | DB trigger exception |
| Complaint deletion guard | `DELETE FROM complaints` when linked `response_plans` exists | `IntegrityError` (`ON DELETE RESTRICT`) |
| Actor/reviewer deletion guard | `DELETE FROM users` when referenced by `audit_log.actor_id` or `response_plans.reviewed_by` | `IntegrityError` (`ON DELETE RESTRICT`) |
| Confidence score bounds | `complaint_themes.confidence BETWEEN 0.0 AND 1.0` | `IntegrityError` |
| Tagging method allowlist | `complaint_themes.method IN ('keyword', 'llm', 'manual')` | `IntegrityError` |
| Agent run step bounds | `agent_runs.step_count BETWEEN 0 AND 8` | `IntegrityError` |
| Vector nullability | `doc_chunks.embedding NOT NULL`; `complaints.embedding NULL` allowed | `IntegrityError` on NULL chunk embedding |
| Foreign keys enforced | `complaint_themes`, `response_plans`, `agent_runs`, `audit_log` | `IntegrityError` on orphan ref |
| Audit immutability | `UPDATE`, `DELETE`, **or `TRUNCATE`** on `audit_log` | DB trigger exception |

---

## 5. `Makefile` Targets

| Target | Command |
|--------|---------|
| `migrate` | `docker compose exec backend alembic upgrade head` |
| `seed` | `docker compose exec backend python -m scripts.seed` |
