# Implementation Plan: Core Data Schema & Seed Baseline (`002-schema`)

**Branch**: `002-schema` | **Date**: 2026-12-30 *(updated after design review)* | **Spec**: [spec.md](./spec.md)

**Note**: Generated via `/speckit-plan` using the fixed stack in [AGENTS.md](../../AGENTS.md) §3, folder layout in [docs/context/voiceofcustomer-folders-and-deps.md](../../docs/context/voiceofcustomer-folders-and-deps.md), [ADR-001](../../docs/adr/001-embedding-backend.md), and [ADR-002](../../docs/adr/002-pgvector-not-separate-store.md).

## Summary

Implement the PostgreSQL 16 + `pgvector` schema foundation for VoiceOfCustomer (`UBI-EC27-13`): SQLAlchemy 2 ORM models for all **9 mandated tables** (`complaints`, `themes`, `complaint_themes`, `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`, `doc_chunks`), deterministic `MetaData` naming conventions, a single initial Alembic migration (`0001_initial.py`) with `pgvector`, strong approval/audit DB protections, an idempotent CLI seed script (`backend/scripts/seed.py`) for the two demo accounts (`handler`, `approver`), and isolated `_test` PostgreSQL integration tests.

Key approved decisions (including 2026-12-30 design review hardening):
- **Q1 → B + review hardening (`SCHM-04`, `SCHM-05`)**: `response_plans.status` allows `draft`, `ready_to_send`, and `rejected` (default `draft`). Non-draft plans require **both** `decided_at IS NOT NULL` **and** `reviewed_by IS NOT NULL`, are frozen by trigger (`BEFORE UPDATE OR DELETE`), and `response_plans.complaint_id` uses `ON DELETE RESTRICT`.
- **Q2 → C + review hardening (`SCHM-09`, ADR-002)**: `doc_chunks.embedding` is `VECTOR(768) NOT NULL`; `complaints.embedding` is `VECTOR(768) NULL`. Both use plain HNSW (`vector_cosine_ops`) indexes (no `WHERE` clause needed — `pgvector` HNSW already skips `NULL`s).
- **Q3 → B (`SCHM-11`)**: `seed.py` seeds only the two demo user accounts (`handler`, `approver`); `004-themes` owns the starter `themes` catalog.
- **Audit immutability (`SCHM-06`)**: `audit_log` blocks `UPDATE`, `DELETE`, **and** `TRUNCATE` via trigger; `audit_log.actor_id` and `response_plans.reviewed_by` use `ON DELETE RESTRICT` so FKs never collide with the append-only trigger.
- **CFPB `state` width**: `complaints.state` is `VARCHAR(64)` (fits `"UNITED STATES MINOR OUTLYING ISLANDS"`).
- **Safe test DB isolation**: Schema/seed integration tests require an explicit `TEST_DATABASE_URL` ending in `_test` (zero fallback to `DATABASE_URL`).

## Technical Context

**Language/Version**: Python 3.12 (backend)

**Primary Dependencies** *(approved & installed in `T001` — `backend/pyproject.toml` / `backend/uv.lock`)*:
- **Core**: `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `psycopg[binary]`, `pydantic>=2`, `pydantic-settings`, `structlog`
- **Added in `002-schema` (`T001`, completed)**: `alembic>=1.20.1`, `pgvector>=0.5.1`, `bcrypt>=5.1.0` *(direct `bcrypt` replaces unmaintained `passlib` 1.7.4)*
- **Still deferred**: `python-jose[cryptography]`, `python-multipart` (`005-auth`), `langchain*`, `langgraph` (`008-rag` / `009-agent`)

**Dev Dependencies**: `httpx`, `pytest`, `pytest-cov`, `ruff`

**Storage**: PostgreSQL 16 + `pgvector` (`pgvector/pgvector:pg16`). `infra/postgres/init.sql` enables `vector`; `0001_initial.py` also runs `CREATE EXTENSION IF NOT EXISTS vector;` so migrations succeed against any truly empty Postgres 16 + `pgvector` DB.

**Testing**: `pytest` + `pytest-cov` (backend line coverage ≥ 60%). Existing `001-skeleton` tests and model-metadata tests run DB-free; schema/seed integration tests require an explicit `TEST_DATABASE_URL` whose database name ends in `_test` (disposable `pgvector/pgvector:pg16` container locally on `127.0.0.1:5433/voc_test`, and dedicated `voc_test` database in `.github/workflows/ci.yml`), with zero internet, zero paid keys, and zero Ollama runtime.

**Target Platform**: Local Docker Compose (`postgres` + `backend`, 8 GB RAM laptop target) and GitHub Actions Ubuntu CI runner.

**Project Type**: Relational + vector database schema layer, versioned migration, and idempotent CLI seeding tool inside `backend/`.

**Constraints**: Zero paid API keys; zero AWS dependencies; zero plaintext passwords or committed real secrets (`AC-14`); TDD RED → GREEN → REFACTOR → COMMIT; **batched cohesive tasks per turn** (updated 2026-12-30 to protect the Jan 2 submission deadline).

## Constitution Check

### Pre-Design & Post-Review Gate

| Principle | Status | Verification |
|-----------|--------|--------------|
| I. Teaching Mode & Co-Building | PASS | Cohesive batch explanations + recaps + learning-log updates; [ADR-002](../../docs/adr/002-pgvector-not-separate-store.md) accepted (2/3 ADRs done). |
| II. Test-First Development | PASS | Failing tests written before models and before `0001_initial.py`; destructive tests strictly isolated to `_test` Postgres DB; coverage ≥ 60%. |
| III. Fixed, Free, Local-First Stack | PASS | PostgreSQL 16 + `pgvector`, SQLAlchemy 2, Alembic, direct `bcrypt` — zero paid keys or AWS. |
| IV. Hard Architectural & AI Safety Contracts | PASS | All 9 tables verbatim; `draft` default; decided `response_plans` frozen & require reviewer + timestamp; `audit_log` blocks `UPDATE`/`DELETE`/`TRUNCATE`; `ON DELETE RESTRICT` protects complaints & audit actors. |
| V. Security, Data Hygiene & Change Control | PASS | `SEED_*` passwords use `SecretStr` + `.env.example` dummy values; `alembic.ini` credential-free; `TEST_DATABASE_URL` guard prevents accidental wipe of `voc`. |

## Project Structure

```text
.env.example                           # (done T002) placeholder SEED_* vars
.github/workflows/ci.yml               # (modify) create voc_test DB & pass TEST_DATABASE_URL
Makefile                               # (modify) add `migrate` and wire `seed`
backend/
├── Dockerfile                         # (modify) COPY alembic.ini, alembic/, scripts/ into /app
├── pyproject.toml                     # (done T001) alembic, pgvector, bcrypt installed
├── uv.lock                            # (done T001) locked
├── alembic.ini                        # (new) credential-free Alembic config
├── alembic/
│   ├── env.py                         # (new) honors programmatic sqlalchemy.url, else EnvironmentSettings.DATABASE_URL
│   ├── script.py.mako                 # (new) standard Alembic template
│   └── versions/
│       └── 0001_initial.py            # (new) pgvector ext + 9 tables + constraints + HNSW/lookup indexes + triggers
├── app/
│   ├── config.py                      # (done T002) optional SEED_* settings (SecretStr passwords)
│   └── models/
│       ├── __init__.py                # (new) exports Base + all 9 ORM classes
│       ├── base.py                    # (new) DeclarativeBase + deterministic MetaData naming_convention
│       ├── complaint.py               # (new) Complaint (natural PK complaint_id, state VARCHAR(64), nullable Vector(768))
│       ├── theme.py                   # (new) Theme, ComplaintTheme
│       ├── user.py                    # (new) User (handler/approver, lower(email) unique index)
│       ├── agent_run.py               # (new) AgentRun
│       ├── response_plan.py           # (new) ResponsePlan (decided_at + reviewed_by check, ON DELETE RESTRICT)
│       ├── audit_log.py               # (new) AuditLog (ON DELETE RESTRICT actor_id, append-only)
│       ├── quality_check.py           # (new) QualityCheck
│       └── doc_chunk.py               # (new) DocChunk (NOT NULL Vector(768))
├── scripts/
│   ├── __init__.py                    # (new) package marker
│   └── seed.py                        # (new) idempotent CLI seeding handler + approver users only
└── tests/
    ├── test_config_and_db.py          # (done T002) config + SEED_* SecretStr tests
    ├── test_models_metadata.py        # (new) unit tests for Base, 9 models, naming conventions, constraints
    ├── test_schema.py                 # (new) _test Postgres integration tests: upgrade/downgrade/upgrade, constraints, triggers, indexes, alembic check
    └── test_seed.py                   # (new) _test Postgres integration tests: bcrypt, idempotency, secret-free logs, unmigrated failure
```

## Complexity Tracking

No Constitution Check violations.
