# Implementation Plan: Core Data Schema & Seed Baseline (`002-schema`)

**Branch**: `002-schema` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Note**: Generated via `/speckit-plan` using the fixed stack in [AGENTS.md](../../AGENTS.md) §3, folder layout and dependency list in [docs/context/voiceofcustomer-folders-and-deps.md](../../docs/context/voiceofcustomer-folders-and-deps.md), [ADR-001](../../docs/adr/001-embedding-backend.md), and [ADR-002](../../docs/adr/002-pgvector-not-separate-store.md). No dependencies outside the approved §3 list are proposed.

## Summary

Implement the PostgreSQL 16 + `pgvector` schema foundation for VoiceOfCustomer (`UBI-EC27-13`): SQLAlchemy 2 ORM models for all **9 mandated tables** (`complaints`, `themes`, `complaint_themes`, `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`, `doc_chunks`), a deterministic `MetaData` naming convention, a single initial Alembic migration (`0001_initial.py`) that enables `pgvector` and builds all tables, constraints, indexes, and the append-only `audit_log` guard trigger cleanly from an empty database (with clean downgrade), an idempotent CLI seed script (`backend/scripts/seed.py`) that creates only the two demo accounts (`handler`, `approver`) using environment-driven placeholder credentials and non-plaintext password hashes, and offline-safe integration tests against a test PostgreSQL database.

Key approved spec decisions reflected throughout:
- **Q1 → B (`SCHM-04`, `SCHM-05`)**: `response_plans.status` allows `draft`, `ready_to_send`, and `rejected` (default `draft`), with `decided_at` required whenever status is non-draft and optional `review_note`.
- **Q2 → C (`SCHM-09`, ADR-002)**: `doc_chunks.embedding` is `vector(768) NOT NULL`; `complaints.embedding` is `vector(768) NULL` with a partial HNSW index (`WHERE embedding IS NOT NULL`).
- **Q3 → B (`SCHM-11`)**: `seed.py` seeds only the two demo user accounts (`handler`, `approver`); `004-themes` owns creating the starter `themes` catalog.

## Technical Context

**Language/Version**: Python 3.12 (backend)

**Primary Dependencies** *(strictly from `docs/context/voiceofcustomer-folders-and-deps.md` §3 — developer approval required before `uv add`)*:
- **Already installed**: `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `psycopg[binary]`, `pydantic>=2`, `pydantic-settings`, `structlog`
- **To be added in `002-schema` (deferred in `backend/pyproject.toml`, awaiting developer approval)**:
  - `alembic` — schema migrations
  - `pgvector` — SQLAlchemy `Vector` column type & Postgres vector support
  - `passlib[bcrypt]` *(pulled forward from `005-auth`, see [research.md](./research.md) §2 for `bcrypt<4.1` compatibility pin or direct `bcrypt` alternative)* — non-plaintext password hashing compatible with `005-auth`
- **Still deferred**: `python-jose[cryptography]`, `python-multipart` (`005-auth`), `langchain*`, `langgraph` (`008-rag` / `009-agent`)

**Dev Dependencies** *(already installed)*: `httpx`, `pytest`, `pytest-cov`, `ruff`

**Storage**: PostgreSQL 16 + `pgvector` (`pgvector/pgvector:pg16`). `infra/postgres/init.sql` already enables `vector`; `0001_initial.py` also executes `CREATE EXTENSION IF NOT EXISTS vector;` so migrations work against any truly empty Postgres 16 + `pgvector` DB.

**Testing**: `pytest` + `pytest-cov` (backend line coverage ≥ 60%). Existing `001-skeleton` tests remain DB-free; new schema/seed tests run against an isolated test PostgreSQL database (`TEST_DATABASE_URL`, matching the `pgvector/pgvector:pg16` service container already running in `.github/workflows/ci.yml`), requiring zero internet, zero paid keys, and zero Ollama runtime.

**Target Platform**: Local Docker Compose (`postgres` + `backend`, 8 GB RAM laptop target) and GitHub Actions Ubuntu CI runner.

**Project Type**: Relational + vector database schema layer, versioned migration, and idempotent CLI seeding tool inside `backend/`.

**Performance Goals**: Clean migration and seed complete in seconds locally; B-tree, composite, GIN/lookup, and HNSW indexes support responsive filtering/trends/similarity queries at 100,000+ complaint rows on an 8 GB RAM laptop.

**Constraints**: Zero paid API keys; zero AWS dependencies; zero plaintext passwords or committed real secrets (`AC-14`); ask developer before adding dependencies (`AGENTS.md` §8, Constitution Principle V); TDD RED → GREEN → REFACTOR → COMMIT with teaching-mode pacing (max 1 task per turn).

**Scale/Scope**: `002-schema` only — 9 ORM models, 1 Alembic initial revision (`0001_initial.py`), 1 seed script (`handler` + `approver` users only), updated `config.py` / `.env.example` / `backend/Dockerfile` / `Makefile`, and schema + seed tests. No new API endpoints, no CFPB loading (`003-pipeline`), no themes catalog (`004-themes`), no JWT login (`005-auth`).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Design Gate (Before Phase 0)

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Teaching Mode & Co-Building (NON-NEGOTIABLE) | PASS | Decomposes cleanly into one-concept-at-a-time tasks (declarative Base, migrations, constraints, pgvector, hashing, idempotent seeding). [ADR-002](../../docs/adr/002-pgvector-not-separate-store.md) accepted (2/3 ADRs done). |
| II. Test-First Development (NON-NEGOTIABLE) | PASS | Every model constraint, migration upgrade/downgrade/re-upgrade, and idempotent seed behavior gets a failing pytest test first against test Postgres (no Ollama/internet), keeping coverage ≥ 60%. |
| III. Fixed, Free, Local-First Stack | PASS | Uses PostgreSQL 16 + `pgvector`, SQLAlchemy 2, Alembic, `passlib[bcrypt]`/`bcrypt` — all from the fixed §3 stack. Zero paid keys or AWS. |
| IV. Hard Architectural & AI Safety Contracts | PASS | Creates all 9 mandated tables verbatim (`complaints`, `themes`, `complaint_themes`, `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`, `doc_chunks`). Default status is `draft`; append-only `audit_log` enforced by DB trigger. |
| V. Security, Data Hygiene & Change Control | PASS | Seed credentials use `SecretStr` + `.env.example` dummy values; never printed/logged. Developer approval will be requested explicitly before running `uv add` for `alembic`, `pgvector`, and password hashing. |

### Post-Design Re-Check (After Phase 1)

| Principle | Status | Verification |
|-----------|--------|--------------|
| I. Teaching Mode & Co-Building | PASS | [research.md](./research.md), [data-model.md](./data-model.md), [contracts/schema-and-seed.md](./contracts/schema-and-seed.md), and [quickstart.md](./quickstart.md) align cleanly with single-task TDD execution. |
| II. Test-First Development | PASS | Contract explicitly specifies exact constraint names, invalid-write assertions, upgrade/downgrade/upgrade checks, and seed idempotency checks before implementation begins. |
| III. Fixed, Free, Local-First Stack | PASS | Zero extra services or non-stack libraries introduced. `pgvector` reuses the existing Postgres container per ADR-002. |
| IV. Hard Architectural & AI Safety Contracts | PASS | All 9 tables, role checks (`handler`/`approver`), plan status checks (`draft`/`ready_to_send`/`rejected`), `decided_at` check, confidence bounds `[0,1]`, and `audit_log` immutability trigger are enforced in Postgres. |
| V. Security, Data Hygiene & Change Control | PASS | Functional `lower(email)` unique index, `SecretStr` seed passwords, zero passwords in logs, `alembic.ini` reads URL dynamically from `EnvironmentSettings`, no hard-coded secrets. |

## Project Structure

### Documentation (this feature)

```text
specs/002-schema/
├── plan.md                        # This file (/speckit-plan output)
├── research.md                    # Phase 0 technical decisions & trade-offs
├── data-model.md                  # Phase 1 full 9-table ERD, columns, constraints, indexes
├── quickstart.md                  # Phase 1 validation & test commands
├── contracts/
│   └── schema-and-seed.md         # Migration CLI, seed CLI, env vars, and DB integrity contracts
├── checklists/
│   └── requirements.md            # Spec quality checklist (16/16 passed)
└── tasks.md                       # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (changes scoped to `002-schema`)

```text
.env.example                           # (modify) add placeholder SEED_HANDLER_* / SEED_APPROVER_* vars
Makefile                               # (modify) wire `make seed` and add `make migrate` helper
backend/
├── Dockerfile                         # (modify) COPY alembic.ini, alembic/, scripts/ into /app
├── pyproject.toml                     # (modify, with approval) add alembic, pgvector, passlib[bcrypt]+bcrypt<4.1 (or bcrypt)
├── uv.lock                            # (modify, with approval) locked via uv add
├── alembic.ini                        # (new) Alembic config (no hard-coded DB URL)
├── alembic/
│   ├── env.py                         # (new) loads DATABASE_URL from app.config + Base.metadata
│   ├── script.py.mako                 # (new) standard Alembic revision template
│   └── versions/
│       └── 0001_initial.py            # (new) pgvector ext + 9 tables + constraints + indexes + audit trigger
├── app/
│   ├── config.py                      # (modify) add optional SEED_* settings (SecretStr passwords)
│   └── models/
│       ├── __init__.py                # (new) exports Base + all 9 ORM classes
│       ├── base.py                    # (new) DeclarativeBase + deterministic MetaData naming_convention
│       ├── complaint.py               # (new) Complaint (natural PK complaint_id, nullable Vector(768))
│       ├── theme.py                   # (new) Theme, ComplaintTheme
│       ├── response_plan.py           # (new) ResponsePlan (draft/ready_to_send/rejected, decided_at check)
│       ├── user.py                    # (new) User (handler/approver, lower(email) unique index)
│       ├── audit_log.py               # (new) AuditLog (append-only)
│       ├── quality_check.py           # (new) QualityCheck
│       ├── agent_run.py               # (new) AgentRun
│       └── doc_chunk.py               # (new) DocChunk (NOT NULL Vector(768))
├── scripts/
│   ├── __init__.py                    # (new) package marker for `python -m scripts.seed`
│   └── seed.py                        # (new) idempotent CLI seeding handler + approver users only
└── tests/
    ├── test_models_metadata.py        # (new) offline unit tests for table list, constraints, naming, password hash
    ├── test_schema.py                 # (new) Postgres integration tests: upgrade/downgrade/upgrade, constraints, trigger, indexes
    └── test_seed.py                   # (new) Postgres integration tests: seed idempotency, non-plaintext hashes, unmigrated failure
```

**Structure Decision**: Matches [docs/context/voiceofcustomer-folders-and-deps.md](../../docs/context/voiceofcustomer-folders-and-deps.md) §1 exactly (`backend/alembic/versions/0001_initial.py`, `backend/app/models/*.py`, `backend/scripts/seed.py`). Existing `001-skeleton` files (`health.py`, `main.py`, `logging.py`, `errors.py`, `test_health.py`, `test_config_and_db.py`) stay untouched.

## Complexity Tracking

No Constitution Check violations. No complexity exemptions required.
