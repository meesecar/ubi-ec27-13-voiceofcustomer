# Quickstart Validation Guide: Core Data Schema & Seed Baseline (`002-schema`)

**Feature**: `002-schema` | **Spec**: [spec.md](./spec.md) | **Data Model**: [data-model.md](./data-model.md) | **Contracts**: [schema-and-seed.md](./contracts/schema-and-seed.md)

Use these checks to verify `002-schema` end-to-end once implementation is complete.

---

## Prerequisites

- `.env` copied from `.env.example` (contains only placeholder local values).
- Dependencies installed in `backend/` (`uv sync --locked`) after developer approval of `alembic`, `pgvector`, and password hashing package.
- A running PostgreSQL 16 + `pgvector` instance (either via `docker compose up -d postgres` or a test Postgres container on `127.0.0.1:5432` as in `.github/workflows/ci.yml`).

---

## 1. Offline Unit Checks (no DB required)

```bash
cd backend
uv run ruff check .
uv run pytest tests/test_config_and_db.py tests/test_health.py tests/test_models_metadata.py
```

**Expected**: Zero lint errors; all skeleton tests and model-metadata tests pass offline.

---

## 2. Schema Migration & Rollback Round-Trip (Docker Compose)

```bash
docker compose up --build -d postgres backend
make migrate
# Re-run to confirm idempotency (no-op, exit 0)
make migrate
# Verify rollback and clean re-apply
docker compose exec backend alembic downgrade base
docker compose exec backend alembic upgrade head
```

**Expected**:
- All 9 tables exist: `complaints`, `themes`, `complaint_themes`, `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`, `doc_chunks`.
- Downgrade + re-upgrade succeed with zero errors or leftover artifacts.

---

## 3. Idempotent User Seeding (Docker Compose)

```bash
make seed
# Re-run to verify zero duplicates
make seed
```

**Expected**:
- First run logs `action="created"` for both `handler` and `approver` (no passwords or hashes printed).
- Second run logs `action="skipped"` for both; `SELECT count(*) FROM users;` equals `2`.
- `SELECT count(*) FROM themes;` equals `0` (`Q3 → B`).
- `SELECT password_hash FROM users;` shows bcrypt hashes (`$2...`), never plaintext.

---

## 4. Automated Test Suite & Coverage Gate

With a test PostgreSQL 16 + `pgvector` database reachable via `TEST_DATABASE_URL` (or `DATABASE_URL`):

```bash
cd backend
TEST_DATABASE_URL=postgresql+psycopg://voc:<password>@127.0.0.1:5432/voc \
  uv run pytest --cov
```

**Expected**:
- Every test in `test_schema.py` and `test_seed.py` passes (all constraints in [schema-and-seed.md](./contracts/schema-and-seed.md) §4 enforced, append-only `audit_log` trigger blocks `UPDATE`/`DELETE`, seed fails cleanly on unmigrated DB, re-seeding adds 0 duplicates).
- Total backend line coverage remains **≥ 60%**.

---

## 5. Secret Hygiene Check (`AC-14`)

```bash
git status
rg -n "change_me|password" backend/alembic.ini backend/scripts/seed.py backend/app/config.py .env.example
```

**Expected**:
- `alembic.ini` contains zero credentials or DB URLs.
- Only clearly marked dummy placeholders appear in `.env.example` and `config.py`.
- Zero passwords or hashes appear in seed logs or committed history.
