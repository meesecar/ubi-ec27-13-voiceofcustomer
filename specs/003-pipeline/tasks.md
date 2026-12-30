---

description: "Simple, test-first task list for 003-pipeline (10 small steps)"
---

# Tasks: Complaint Data Pipeline & Quality Checks (`003-pipeline`)

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/pipeline-cli.md](./contracts/pipeline-cli.md)

**Approved Packages (2026-12-30)**: `pandas`, `pyarrow`, `requests`, `psycopg[binary]`, `sqlalchemy>=2`, `pydantic-settings`, `typer` (dev: `pytest`, `ruff`).

**Rule**: Always write the failing test first (`RED`), then write the simplest code to make it pass (`GREEN`), then clean up and run `ruff` (`REFACTOR`).

## Format: `[ID] [P?] [Story?] Description with file path [PIPE/AC tags]`

---

## Phase 1: Setup

- [X] T001 Create `pipelines/pyproject.toml` and lock `pipelines/uv.lock` with the approved §4 packages `[PIPE-01, PIPE-10]`

---

## Phase 2: Cleaning & Summary Layers (Bronze → Silver → Gold)

- [X] T002 Write failing offline tests in `pipelines/tests/test_cleaning.py` checking: column rename, 3-product filter, trimming spaces, blank optional fields → `None`, full territory `state` preserved (`UNITED STATES MINOR OUTLYING ISLANDS`), dropping missing required fields/bad dates, duplicate `complaint_id` removal (keep last), and gold totals matching silver row count `[PIPE-03, PIPE-04, PIPE-10, AC-03]`
- [X] T003 [US1] Implement `pipelines/storage.py` (data folder paths), `pipelines/bronze_to_silver.py` (clean CSV → `silver/complaints.parquet`), and `pipelines/silver_to_gold.py` (`gold/monthly_issue_trends.parquet` and `gold/theme_summary.parquet`) until `T002` passes `[PIPE-03, PIPE-04]`

---

## Phase 3: Quality Checks & Strict Gate (The Bouncer)

- [X] T004 [US2] Write failing offline tests in `pipelines/tests/test_quality.py` checking all 5 rules pass on clean data and catch bad rows (missing required fields, duplicate ID, wrong product, invalid/out-of-range date, invalid `timely_response`) `[PIPE-05, PIPE-10]`
- [X] T005 [US2] Implement `pipelines/quality.py` returning the 5 check results under one `run_id` until `T004` passes `[PIPE-05]`

---

## Phase 4: Fetching Real Public CFPB Data (`Q1 → A`, `Q3 → A`)

- [X] T006 [US3] Write failing offline tests in `pipelines/tests/test_fetch.py` (fake HTTP response — zero internet needed) verifying default `from_date` (`2023-01-01`), product query params, and streaming to `bronze/` `[PIPE-02, PIPE-08, PIPE-10]`
- [X] T007 [US3] Implement `pipelines/fetch_cfpb.py` (official CFPB zip streaming downloader + `--zip-file`, retries, `--limit`), and pull 1,000 real public CFPB rows with narratives (`334`/`333`/`333`) from the official July 2026 FOIA archive into `pipelines/data/sample/complaints_1k.csv` `[PIPE-02, PIPE-07, PIPE-08, AC-14]`

---

## Phase 5: Safe Database Load & Single Command (`run.py`)

- [X] T008 [US1, US2] Write failing `_test` PostgreSQL tests in `pipelines/tests/test_idempotent.py` (requires explicit `TEST_DATABASE_URL` ending in `_test`, zero fallback to `DATABASE_URL`) checking: 2 runs add **0 duplicates**, existing `complaints.embedding` and `ingested_at` survive re-run, 5 rows written to `quality_checks`, **strict gate** skips loading `complaints` and exits non-zero when a check fails, and clear error on unmigrated DB `[PIPE-01, PIPE-05, PIPE-06, PIPE-09, PIPE-10, AC-01]`
- [X] T009 [US1, US2] Implement `pipelines/load_postgres.py` (schema check, save `quality_checks`, strict gate, batched `ON CONFLICT (complaint_id) DO UPDATE` excluding `embedding` & `ingested_at`) and `pipelines/run.py` (Typer CLI) until `T008` passes `[PIPE-01, PIPE-05, PIPE-06, PIPE-09, AC-01]`

---

## Phase 6: Docker, CI & Learning Log

- [ ] T010 Update `pipelines/Dockerfile`, `.github/workflows/ci.yml` (add `pipeline` lint + pytest + `voc_test` idempotency job), run [quickstart.md](./quickstart.md) verification and `git ls-files pipelines/data/` hygiene check (`AC-14`), and append `medallion architecture` and `upsert` to `docs/learning-log.md` `[PIPE-01, PIPE-07, PIPE-10, AC-01, AC-14]`

---

## Order of Work

`T001` → `T002–T003` (clean & summarize) → `T004–T005` (quality checks) → `T006–T007` (fetch + real 1k sample) → `T008–T009` (save to DB + `run.py`) → `T010` (Docker, CI, final check).
