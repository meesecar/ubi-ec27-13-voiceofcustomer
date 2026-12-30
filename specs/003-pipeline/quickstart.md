# Quickstart Validation Guide: Complaint Data Pipeline (`003-pipeline`)

**Feature**: `003-pipeline` | **Spec**: [spec.md](./spec.md) | **Contract**: [pipeline-cli.md](./contracts/pipeline-cli.md)

---

## 1. Offline Unit Checks (no DB, no internet)

```bash
cd pipelines
uv run ruff check .
uv run pytest tests/test_cleaning.py tests/test_quality.py tests/test_fetch.py
```

---

## 2. Isolated `_test` PostgreSQL Idempotency Verification

```bash
docker run --rm -d --name voc-test-pg \
  -e POSTGRES_USER=voc -e POSTGRES_PASSWORD=test_only -e POSTGRES_DB=voc_test \
  -p 127.0.0.1:5433:5432 pgvector/pgvector:pg16

cd backend
TEST_DATABASE_URL=postgresql+psycopg://voc:test_only@127.0.0.1:5433/voc_test \
  uv run python -c "from alembic import command; from tests.test_schema import make_alembic_config; command.upgrade(make_alembic_config('postgresql+psycopg://voc:test_only@127.0.0.1:5433/voc_test'), 'head')"

cd ../pipelines
TEST_DATABASE_URL=postgresql+psycopg://voc:test_only@127.0.0.1:5433/voc_test \
  uv run pytest tests/test_idempotent.py

docker stop voc-test-pg
```

**Expected**:
- Two consecutive runs load the same complaint count (`0` duplicates added).
- Pre-populated `complaints.embedding` survives re-run unchanged.
- Each run writes `5` passing rows to `quality_checks` sharing one `run_id`.
- A failing check triggers the strict gate (writes failed check, skips loading `complaints`, exits non-zero).

---

## 3. Dry-Run & Compose Run on Sample Data

```bash
cd pipelines
uv run python run.py --source sample --skip-db

# Or full Docker Compose run after `docker compose up -d postgres backend && make migrate`:
docker compose --profile pipeline run --rm pipeline
# Re-run to verify 0 duplicates:
docker compose --profile pipeline run --rm pipeline
```

---

## 4. Data Hygiene Check (`AC-14`)

```bash
git status
git ls-files pipelines/data/
```

**Expected**: Only `.gitkeep` files and `pipelines/data/sample/complaints_1k.csv` appear — **0** files under `bronze/`, `silver/`, `gold/`, and **0** `.parquet` files tracked.
