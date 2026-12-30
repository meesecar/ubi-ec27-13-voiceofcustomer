---

description: "TDD task list for 002-schema (16 focused tasks across 9 tables, migration, and user seeding)"
---

# Tasks: Core Data Schema & Seed Baseline (`002-schema`)

**Input**: Design documents from `/specs/002-schema/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md) (`Approved`), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/schema-and-seed.md](./contracts/schema-and-seed.md), [quickstart.md](./quickstart.md)

**Tests**: MANDATORY per `.specify/memory/constitution.md` Principle II and `AGENTS.md` §5. Every test task precedes its implementation task and runs against a local/CI test PostgreSQL 16 + `pgvector` database (no Ollama, no internet, no paid keys).

**Approved Dependencies (2026-12-30)**: `alembic`, `pgvector`, `bcrypt` (direct `bcrypt`, replacing unmaintained `passlib` 1.7.4; see [research.md](./research.md) §2).

**Requirement Tags**: Tasks are tagged with `SCHM-*` (this feature's spec IDs) and/or `AC-*` (`AC-01`, `AC-05`, `AC-06`, `AC-11`, `AC-13`, `AC-14`).

## Format: `[ID] [P?] [Story?] Description with file path [SCHM/AC tags]`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Install approved packages and add placeholder seed configuration.

- [ ] T001 Add approved dependencies `alembic`, `pgvector`, and `bcrypt` to `backend/pyproject.toml` and lock `backend/uv.lock` via `uv add` `[SCHM-01, SCHM-09, SCHM-11]`
- [ ] T002 [P] Add placeholder settings `SEED_HANDLER_EMAIL`, `SEED_HANDLER_PASSWORD`, `SEED_APPROVER_EMAIL`, and `SEED_APPROVER_PASSWORD` (passwords as `SecretStr`) to `.env.example` and `EnvironmentSettings` in `backend/app/config.py` per [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §1 `[SCHM-11, AC-14]`

---

## Phase 2: Foundational (ORM Base & 9 Domain Models)

**Purpose**: Define all 9 SQLAlchemy 2 ORM models with deterministic naming conventions before writing migrations or seed code.

- [ ] T003 Write failing offline unit tests verifying deterministic `MetaData` naming conventions, all 9 table names, primary/foreign keys, check constraints, and `VECTOR(768)` nullability rules in `backend/tests/test_models_metadata.py` `[SCHM-01, SCHM-02, SCHM-03, SCHM-04, SCHM-09, SCHM-10, SCHM-12]`
- [ ] T004 Create `Base(DeclarativeBase)` with deterministic `MetaData(naming_convention=...)` in `backend/app/models/base.py` (depends on T003) `[SCHM-01]`
- [ ] T005 [P] Create `Complaint` in `backend/app/models/complaint.py` (citing [data-model.md](./data-model.md): `complaints.complaint_id`, `complaints.date_received`, `complaints.product`, `complaints.sub_product`, `complaints.issue`, `complaints.sub_issue`, `complaints.narrative`, `complaints.embedding`, `complaints.company`, `complaints.state`, `complaints.zip_code`, `complaints.submitted_via`, `complaints.company_response`, `complaints.timely_response`, `complaints.ingested_at`, `complaints.updated_at`) and `Theme`, `ComplaintTheme` in `backend/app/models/theme.py` (citing `themes.id`, `themes.name`, `themes.description`, `themes.keywords`, `themes.created_at`, `complaint_themes.complaint_id`, `complaint_themes.theme_id`, `complaint_themes.method`, `complaint_themes.confidence`, `complaint_themes.tagged_at`) (depends on T004) `[SCHM-01, SCHM-02, SCHM-03, SCHM-09, SCHM-10, AC-01]`
- [ ] T006 [P] Create `User` in `backend/app/models/user.py` (citing [data-model.md](./data-model.md): `users.id`, `users.email`, `users.full_name`, `users.password_hash`, `users.role`, `users.is_active`, `users.created_at`, `users.updated_at`), `AgentRun` in `backend/app/models/agent_run.py` (citing `agent_runs.id`, `agent_runs.complaint_id`, `agent_runs.triggered_by`, `agent_runs.status`, `agent_runs.step_count`, `agent_runs.duration_ms`, `agent_runs.tool_trace`, `agent_runs.error_summary`, `agent_runs.started_at`, `agent_runs.completed_at`), and `ResponsePlan` in `backend/app/models/response_plan.py` (citing `response_plans.id`, `response_plans.complaint_id`, `response_plans.agent_run_id`, `response_plans.created_by`, `response_plans.reviewed_by`, `response_plans.plan_summary`, `response_plans.draft_reply`, `response_plans.citations`, `response_plans.status`, `response_plans.decided_at`, `response_plans.review_note`, `response_plans.created_at`, `response_plans.updated_at`) (depends on T004) `[SCHM-01, SCHM-02, SCHM-03, SCHM-04, SCHM-05, SCHM-08, SCHM-10, AC-04, AC-05, AC-11, AC-13]`
- [ ] T007 [P] Create `AuditLog` in `backend/app/models/audit_log.py` (citing [data-model.md](./data-model.md): `audit_log.id`, `audit_log.actor_id`, `audit_log.action`, `audit_log.entity_type`, `audit_log.entity_id`, `audit_log.previous_state`, `audit_log.new_state`, `audit_log.reason`, `audit_log.created_at`), `QualityCheck` in `backend/app/models/quality_check.py` (citing `quality_checks.id`, `quality_checks.run_id`, `quality_checks.check_name`, `quality_checks.passed`, `quality_checks.metric_value`, `quality_checks.threshold`, `quality_checks.details`, `quality_checks.executed_at`), and `DocChunk` in `backend/app/models/doc_chunk.py` (citing `doc_chunks.id`, `doc_chunks.doc_source`, `doc_chunks.section`, `doc_chunks.chunk_index`, `doc_chunks.content`, `doc_chunks.chunk_metadata`, `doc_chunks.embedding`, `doc_chunks.created_at`), and re-export `Base` + all 9 models in `backend/app/models/__init__.py` (depends on T004) `[SCHM-01, SCHM-02, SCHM-06, SCHM-07, SCHM-09, SCHM-10, AC-05, AC-06]`

**Checkpoint**: Offline `test_models_metadata.py` passes cleanly for all 9 ORM models.

---

## Phase 3: User Story 1 — Reproducible Schema Setup from Empty Storage (P1) 🎯 MVP

**Goal**: Alembic creates all 9 tables, constraints, indexes, and the append-only `audit_log` trigger from an empty PostgreSQL 16 + `pgvector` DB, handles idempotent re-runs, and rolls back cleanly.

**Independent Test**: Run `alembic downgrade base`, `alembic upgrade head`, repeat `alembic upgrade head`, and inspect all 9 tables exist with zero errors.

- [ ] T008 [US1] Write failing PostgreSQL integration tests for empty-DB `alembic upgrade head`, idempotent re-run, 9-table presence, `alembic downgrade base`, and clean re-upgrade in `backend/tests/test_schema.py` `[SCHM-01, SCHM-12]`
- [ ] T009 [US1] Configure credential-free `backend/alembic.ini`, `backend/alembic/script.py.mako`, `backend/alembic/env.py` (loading `DATABASE_URL` from `app.config.get_settings()` and `Base.metadata`), and initial migration `backend/alembic/versions/0001_initial.py` (`CREATE EXTENSION IF NOT EXISTS vector`, all 9 tables, constraints, functional email index, append-only `audit_log` trigger/function, and clean `downgrade()`) (depends on T005, T006, T007, T008) `[SCHM-01, SCHM-02, SCHM-03, SCHM-04, SCHM-06, SCHM-09]`

**Checkpoint**: US1 MVP verified — empty DB migrates, re-runs as a no-op, downgrades, and re-upgrades cleanly.

---

## Phase 4: User Story 2 — Enforced Data Integrity & Safe Defaults (P1)

**Goal**: Prove PostgreSQL itself rejects every invalid write defined in [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §4 and blocks `audit_log` mutations.

**Independent Test**: Attempt each invalid write (duplicate keys, case-insensitive email duplicate, invalid role/status, `decided_at` mismatch, out-of-range confidence/steps, NULL chunk embedding, orphan FK, `audit_log` UPDATE/DELETE) and verify every one raises an error while valid rows succeed.

- [ ] T010 [US2] Add PostgreSQL integrity-violation and trigger tests to `backend/tests/test_schema.py` covering every row in [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §4 (including `complaints.embedding` nullable allowed vs `doc_chunks.embedding` `NOT NULL`, `response_plans.status` default `'draft'`, `decided_at` consistency, and `audit_log` immutability trigger) (depends on T009) `[SCHM-02, SCHM-03, SCHM-04, SCHM-05, SCHM-06, SCHM-08, SCHM-09, SCHM-12, AC-01, AC-05]`
- [ ] T011 [US2] Verify `backend/tests/test_schema.py` passes against test Postgres, fixing any constraint, server-default, or trigger gap in `backend/app/models/*.py` or `backend/alembic/versions/0001_initial.py` (depends on T010) `[SCHM-02, SCHM-03, SCHM-04, SCHM-05, SCHM-06, SCHM-08, SCHM-09]`

**Checkpoint**: All 14 database integrity guarantees enforced at the PostgreSQL layer.

---

## Phase 5: User Story 3 — Repeatable Baseline Seed Accounts (P2)

**Goal**: Seed only the two demo user accounts (`handler`, `approver`) idempotently with bcrypt hashes, env-driven placeholder defaults, zero leaked passwords, and a clear failure message if unmigrated.

**Independent Test**: Run `seed.py` twice on a migrated DB → exactly 2 users (`handler`, `approver`) with `$2b$` hashes, 0 themes, no passwords in stdout/logs; run on an empty DB → clear non-zero exit message.

- [ ] T012 [US3] Write failing tests for bcrypt hashing helper, initial seeding (`handler` + `approver` only, `themes` count `0`), idempotent re-run (0 duplicates, password preserved), secret-free log output, and unmigrated DB failure message in `backend/tests/test_seed.py` `[SCHM-11, SCHM-12, AC-11, AC-14]`
- [ ] T013 [US3] Implement `backend/scripts/__init__.py` and `backend/scripts/seed.py` per [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §3 (checks `users` exists, normalizes email lowercase, hashes with `bcrypt`, skips existing accounts, logs `email`/`role`/`action` only) (depends on T002, T006, T009, T012) `[SCHM-11, AC-11, AC-14]`

**Checkpoint**: US3 verified — repeatable, secret-safe user seeding with 0 duplicate accounts.

---

## Phase 6: User Story 4 — Fast Lookups & Vector Indexing (P2)

**Goal**: Ensure every filtering, trend, queue, audit, trace, and `pgvector` HNSW similarity index from [data-model.md](./data-model.md) exists and supports cosine distance queries.

**Independent Test**: Introspect `pg_indexes` for all planned B-tree, composite, functional, and HNSW indexes (including the partial `WHERE embedding IS NOT NULL` index on `complaints.embedding`) and execute a cosine similarity query on `doc_chunks` and `complaints`.

- [ ] T014 [US4] Add index-introspection assertions (all B-tree/composite/functional indexes plus HNSW `ix_doc_chunks_embedding_hnsw` and partial HNSW `ix_complaints_embedding_hnsw`) and cosine-distance query test to `backend/tests/test_schema.py`, adding any missing index in `backend/alembic/versions/0001_initial.py` (depends on T009, T011) `[SCHM-10, SCHM-12]`

**Checkpoint**: All primary query paths and vector indexes verified in PostgreSQL.

---

## Phase 7: Polish, Packaging & Final Verification

**Purpose**: Wire Docker/Makefile ergonomics and run full quality, coverage, and hygiene gates.

- [ ] T015 Update `backend/Dockerfile` to copy `alembic.ini`, `alembic/`, and `scripts/` into `/app`, and update `Makefile` to add `migrate` and wire `seed` per [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §5 (depends on T009, T013) `[SCHM-01, SCHM-11]`
- [ ] T016 Run [quickstart.md](./quickstart.md) validation (`uv run ruff check .`, full `uv run pytest --cov` ≥ 60% against test Postgres, secret scan of `alembic.ini`/`seed.py`/`config.py`/`.env.example`, and Compose migrate/seed round-trip), append new concepts (`ORM`, `migration`, `bcrypt`, `append-only trigger`) to `docs/learning-log.md`, and verify `AC-01`, `AC-05`, `AC-11`, `AC-14` (depends on T014, T015) `[SCHM-01..12, AC-14]`

---

## Dependencies & Execution Order

- **Phase 1 (T001–T002)** → **Phase 2 (T003–T007)** → **Phase 3 / US1 MVP (T008–T009)** → **Phase 4 / US2 (T010–T011)** → **Phase 5 / US3 (T012–T013)** & **Phase 6 / US4 (T014)** → **Phase 7 (T015–T016)**.
- Strict TDD order: `T003 → T004–T007`, `T008 → T009`, `T010 → T011`, `T012 → T013`.
- **Parallelizable**: `T001` & `T002`; `T005`, `T006`, & `T007` (after `T004`); `T012`–`T013` & `T014` (after `T011`).
- **Teaching Mode (`AGENTS.md` §6)**: Execute **one task per turn** with pre-task explanation, RED→GREEN→REFACTOR→COMMIT, 3-line recap, and one check question.

## MVP Scope

Completing through **Phase 3 (T001–T009)** delivers the runnable empty-DB → 9-table Alembic migration MVP. Completing **Phase 4–7 (T010–T016)** delivers the full `002-schema` feature ready for PR.
