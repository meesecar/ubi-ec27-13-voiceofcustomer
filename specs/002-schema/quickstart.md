# Quickstart Validation Guide: Core Data Schema & Seed Baseline (`002-schema`)

**Feature**: `002-schema` | **Spec**: [spec.md](./spec.md) | **Data Model**: [data-model.md](./data-model.md) | **Contracts**: [schema-and-seed.md](./contracts/schema-and-seed.md)

---

## 1. Offline Unit Checks (no DB required)

```bash
cd backend
uv run ruff check .
uv run pytest tests/test_config_and_db.py tests/test_health.py tests/test_models_metadata.py
```

---

## 2. Isolated Test PostgreSQL (local machine — NEVER point tests at `voc`!)

Because `docker-compose.yml` keeps port `5432` internal and `backend/Dockerfile` excludes dev packages (`--no-dev`), start a disposable test Postgres 16 + `pgvector` container on `127.0.0.1:5433`:

```bash
docker run --rm -d --name voc-test-pg \
  -e POSTGRES_USER=voc \
  -e POSTGRES_PASSWORD=test_only \
  -e POSTGRES_DB=voc_test \
  -p 127.0.0.1:5433:5432 \
  pgvector/pgvector:pg16

cd backend
TEST_DATABASE_URL=postgresql+psycopg://voc:test_only@127.0.0.1:5433/voc_test \
  uv run pytest --cov

docker stop voc-test-pg
```

**Safety rule**: `test_schema.py` and `test_seed.py` **refuse to run** unless `TEST_DATABASE_URL` points to a database whose name ends in `_test` (no fallback to `DATABASE_URL`).

---

## 3. Schema Migration, `alembic check` & Seeding (Docker Compose)

```bash
docker compose up --build -d postgres backend
make migrate
make migrate   # idempotent no-op
make seed
make seed      # idempotent: 2 users, 0 themes, 0 duplicates
```

---

## 4. Secret Hygiene Check (`AC-14`)

```bash
rg -n "change_me|password" backend/alembic.ini backend/scripts/seed.py backend/app/config.py .env.example
```

**Expected**: `alembic.ini` has zero URLs/credentials; `.env.example` and `config.py` contain dummy placeholders only; zero passwords/hashes appear in seed logs.
