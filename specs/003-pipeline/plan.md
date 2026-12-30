# Implementation Plan: Complaint Data Pipeline & Quality Checks (`003-pipeline`)

**Branch**: `003-pipeline` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md) | **ADR**: [ADR-003](../../docs/adr/003-pandas-pipeline-not-spark.md)

**Note**: Generated via `/speckit-plan` using the fixed stack in [AGENTS.md](../../AGENTS.md) §3, folder layout and dependency list in [docs/context/voiceofcustomer-folders-and-deps.md](../../docs/context/voiceofcustomer-folders-and-deps.md) §§1 & 4, and database schema merged in `002-schema` (`cfa4b68`).

## Summary

Build a single-command, idempotent medallion pipeline (`bronze → silver → gold → quality checks → Postgres upsert`) under `pipelines/` using `pandas` + `pyarrow` + `typer`:
- Fetch **real public US CFPB complaints** (`Q1 → A`) with default window **`2023-01-01` onward** (`Q3 → A`), plus commit a 1,000-row public sample (`pipelines/data/sample/complaints_1k.csv`) so reviewers can run completely offline.
- Clean, type, trim, allowlist-filter (`Credit card`, `Mortgage`, `Checking or savings account`), preserve full territory names in `state` (`VARCHAR(64)`), and deduplicate on `complaint_id` into `pipelines/data/silver/complaints.parquet`.
- Aggregate `pipelines/data/gold/monthly_issue_trends.parquet` (exact reconciliation with silver row count, supporting `AC-03`) and `pipelines/data/gold/theme_summary.parquet` (ready for `004-themes`).
- Execute **5 automated quality checks**, persist outcomes into `quality_checks` under one `run_id`, and enforce a **strict gate (`Q2 → A`)**: if any check fails, skip loading `complaints` and exit non-zero.
- Upsert silver rows into `complaints` on `complaint_id` in safe batches (`ON CONFLICT (complaint_id) DO UPDATE`), explicitly **excluding `embedding` and `ingested_at`** so re-runs add **0 duplicates** (`AC-01`) and preserve existing embeddings.

## Technical Context

**Language/Version**: Python 3.12 (`pipelines/`)

**Primary Dependencies** *(strictly from `docs/context/voiceofcustomer-folders-and-deps.md` §4 — developer approval required before `uv add`)*:
- **Runtime**: `pandas`, `pyarrow`, `requests`, `psycopg[binary]`, `sqlalchemy>=2`, `pydantic-settings`, `typer`
- **Dev**: `pytest`, `ruff`

**Storage**:
- Local medallion directories under `pipelines/data/` (`Path(__file__).resolve().parent / "data"`, matching Docker mount `/app/data` in `docker-compose.yml`): `bronze/` (CSV, gitignored), `silver/` (Parquet, gitignored), `gold/` (Parquet, gitignored), `sample/complaints_1k.csv` (committed).
- PostgreSQL 16 + `pgvector` tables created by `002-schema`: `complaints` and `quality_checks`.

**Testing**: `pytest` (offline-safe unit tests with small CSV fixtures and mocked HTTP for `fetch_cfpb.py`) + isolated `_test` PostgreSQL integration tests (`TEST_DATABASE_URL` ending in `_test`, **zero fallback** to `DATABASE_URL`). Zero Ollama or internet access required during tests.

**Target Platform**: Local Docker Compose (`pipeline` profile) and GitHub Actions Ubuntu CI runner (`pipeline` job added to `.github/workflows/ci.yml`). Target laptop RAM: 8 GB.

**Performance Goals**: Sample 1,000-row run < 60 s (`SC-001`); 100k+ CFPB rows fit cleanly in memory (~100–300 MB) and batch-upsert smoothly.

**Constraints**: Zero paid API keys; zero AWS required; zero raw downloads or `.parquet` files committed (`AC-14`); ask developer before adding dependencies; strict TDD order (failing tests written before each implementing module).

**Scale/Scope**: `003-pipeline` only — no theme tagging (`004-themes`), no auth (`005-auth`), no read APIs (`006-read-api`), no frontend (`007-frontend-core`).

## Constitution Check

### Pre-Design & Post-Design Gate

| Principle | Status | Verification |
|-----------|--------|--------------|
| I. Teaching Mode & Co-Building | PASS | [ADR-003](../../docs/adr/003-pandas-pipeline-not-spark.md) completes **3 / 3** required ADRs. Single-module layout maps cleanly to demo walkthrough. |
| II. Test-First Development | PASS | Every module gets failing offline tests first (cleaning, gold reconciliation, 5 quality checks + strict gate, mocked fetch, `_test` DB idempotency + embedding preservation). |
| III. Fixed, Free, Local-First Stack | PASS | `pandas`, `pyarrow`, `requests`, `psycopg`, `sqlalchemy`, `pydantic-settings`, `typer` — exact §4 stack; zero Spark, zero AWS, zero paid keys. |
| IV. Hard Architectural & AI Safety Contracts | PASS | Single command (`run.py`), upsert on `complaint_id`, `quality_checks` populated every run, strict gate (`Q2 → A`), existing `embedding` preserved, `complaints` never deleted. |
| V. Security, Data Hygiene & Change Control | PASS | Explicit approval gate before `uv add`; `.gitignore` excludes `bronze/*`, `silver/*`, `gold/*`, `*.parquet`; `DATABASE_URL` read from env (never hard-coded); `TEST_DATABASE_URL` `_test` guard enforced. |

## Project Structure

### Documentation (this feature)

```text
specs/003-pipeline/
├── plan.md                        # This file
├── research.md                    # Phase 0 technical decisions (CFPB API, Parquet, upsert, gate)
├── data-model.md                  # Phase 1 bronze/silver/gold schemas & DB mappings
├── quickstart.md                  # Phase 1 runnable validation scenarios
├── contracts/
│   └── pipeline-cli.md            # CLI flags, exit codes, quality check names, env vars
├── checklists/
│   └── requirements.md            # Spec quality checklist (16/16 passed)
└── tasks.md                       # Next phase (/speckit-tasks — NOT created here)
```

### Source Code (matching `voiceofcustomer-folders-and-deps.md` §1)

```text
.github/workflows/ci.yml           # (modify) add `pipeline` job (ruff + pytest + voc_test idempotency)
Makefile                           # (modify) pass sample/args cleanly in `pipeline` target (optional)
pipelines/
├── Dockerfile                     # (modify) uv-managed python:3.12-slim running `python run.py`
├── pyproject.toml                 # (new, after approval) §4 deps
├── uv.lock                        # (new, after approval) locked dependencies
├── storage.py                     # (new) tiny LocalStorage path helper (relative to pipelines/data)
├── fetch_cfpb.py                  # (new) CFPB API CSV fetcher (default --from-date 2023-01-01)
├── bronze_to_silver.py            # (new) normalize, filter 3 products, type, trim, deduplicate
├── silver_to_gold.py              # (new) monthly_issue_trends.parquet + theme_summary.parquet
├── quality.py                     # (new) 5 quality checks + strict-gate evaluation
├── load_postgres.py               # (new) schema check, persist quality_checks, embedding-safe upsert
├── run.py                         # (new) Typer single-command CLI orchestrator
├── data/
│   ├── sample/complaints_1k.csv   # (new, committed) 1,000 real public US CFPB rows (Q1-A)
│   ├── bronze/                    # (gitignored)
│   ├── silver/                    # (gitignored)
│   └── gold/                      # (gitignored)
└── tests/
    ├── test_cleaning.py           # (new) cleaning, territory state, dedup, gold reconciliation
    ├── test_quality.py            # (new) 5 checks passing & failing, strict gate behavior
    ├── test_fetch.py              # (new) mocked HTTP fetch, date window, product filter
    └── test_idempotent.py         # (new) _test Postgres: 0 dups on re-run, embedding preserved, gate skips load, unmigrated DB error
```

**Structure Decision**: Matches `docs/context/voiceofcustomer-folders-and-deps.md` §1 verbatim (`pipelines/` standalone `uv` project, keeping `backend/` slim without `pandas`/`pyarrow`!).

## Complexity Tracking

No Constitution Check violations. No complexity exemptions required.
