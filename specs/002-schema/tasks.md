---

description: "TDD-ordered task list for 002-schema (updated after design review)"
---

# Tasks: Core Data Schema & Seed Baseline (`002-schema`)

**Input**: Design documents from `/specs/002-schema/` (updated 2026-12-30 after design review)

**Execution Pacing**: Strict TDD (`RED → GREEN → REFACTOR → COMMIT`), **batching cohesive tasks per turn** to protect the Jan 2 submission deadline.

**Approved Dependencies (`T001` done)**: `alembic>=1.20.1`, `pgvector>=0.5.1`, `bcrypt>=5.1.0`.

## Format: `[ID] [P?] [Story?] Description with file path [SCHM/AC tags]`

---

## Phase 1: Setup (Complete)

- [X] T001 Add approved dependencies `alembic`, `pgvector`, and `bcrypt` to `backend/pyproject.toml` and lock `backend/uv.lock` via `uv add` `[SCHM-01, SCHM-09, SCHM-11]`
- [X] T002 [P] Add placeholder settings `SEED_HANDLER_EMAIL`, `SEED_HANDLER_PASSWORD`, `SEED_APPROVER_EMAIL`, and `SEED_APPROVER_PASSWORD` (passwords as `SecretStr`) to `.env.example` and `EnvironmentSettings` in `backend/app/config.py` per [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §1 `[SCHM-11, AC-14]`

---

## Phase 2: Foundational — ORM Base & 9 Models (TDD per cohesive slice)

- [X] T003 Write failing offline metadata unit tests for `Base` naming conventions and all 9 models' table names, short constraint names (no doubled `ck_` prefix), `complaints.state` (`VARCHAR(64)`), `ON DELETE RESTRICT` FKs, and `VECTOR(768)` nullability in `backend/tests/test_models_metadata.py` `[SCHM-01..10, SCHM-12]`
- [X] T004 Implement `Base(DeclarativeBase)` with deterministic `MetaData(naming_convention=...)` in `backend/app/models/base.py` and all 9 ORM models (`backend/app/models/complaint.py`, `theme.py`, `user.py`, `agent_run.py`, `response_plan.py`, `audit_log.py`, `quality_check.py`, `doc_chunk.py`, `__init__.py`) citing [data-model.md](./data-model.md) (depends on T003) `[SCHM-01..10, AC-01, AC-04, AC-05, AC-06, AC-11, AC-13]`

---

## Phase 3: US1/US2/US4 — Safe `_test` DB Integration Tests FIRST, then Migration (P1) 🎯 MVP

- [X] T005 [US1, US2, US4] Write failing isolated `_test` PostgreSQL integration tests in `backend/tests/test_schema.py` (enforcing explicit `TEST_DATABASE_URL` ending in `_test`, zero fallback to `DATABASE_URL`) covering:
  - `upgrade head` from empty DB, idempotent re-run, 9 tables, `downgrade base`, clean re-upgrade, and `alembic check`
  - Every integrity rule in [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §4 (including `complaints.state = 'UNITED STATES MINOR OUTLYING ISLANDS'`, `reviewed_by` + `decided_at` check, frozen decided `response_plans` trigger, `ON DELETE RESTRICT` on `complaints`/`users`, `audit_log` blocking `UPDATE`/`DELETE`/`TRUNCATE`)
  - Index introspection (B-tree/composite/`uq_users_email_lower`/plain HNSW on `doc_chunks` and `complaints`) + cosine-distance query `[SCHM-01..10, SCHM-12, AC-01, AC-05]`
- [X] T006 [US1, US2, US4] Configure credential-free `backend/alembic.ini`, `backend/alembic/script.py.mako`, `backend/alembic/env.py` (honoring programmatic `sqlalchemy.url`, else `EnvironmentSettings.DATABASE_URL`), and `backend/alembic/versions/0001_initial.py` (`CREATE EXTENSION IF NOT EXISTS vector`, 9 tables, short-named constraints, `uq_users_email_lower`, plain HNSW indexes, `trg_audit_log_append_only`, `trg_audit_log_no_truncate`, `trg_response_plans_freeze_decided`, clean `downgrade()`) (depends on T004, T005) `[SCHM-01..10, AC-01, AC-05]`

---

## Phase 4: US3 — Idempotent Demo User Seeding (P2)

- [ ] T007 [US3] Write failing tests for bcrypt hashing helper, initial seeding (`handler` + `approver` only, `themes` count `0`), idempotent re-run (0 duplicates, password preserved), secret-free log output, and unmigrated DB failure message in `backend/tests/test_seed.py` (requiring `TEST_DATABASE_URL` ending in `_test`) `[SCHM-11, SCHM-12, AC-11, AC-14]`
- [ ] T008 [US3] Implement `backend/scripts/__init__.py` and `backend/scripts/seed.py` per [contracts/schema-and-seed.md](./contracts/schema-and-seed.md) §3 (`bcrypt`, lowercase email, skips existing, logs `email`/`role`/`action` only) (depends on T002, T004, T006, T007) `[SCHM-11, AC-11, AC-14]`

---

## Phase 5: Packaging, CI & Final Verification

- [ ] T009 Update `backend/Dockerfile` (`COPY alembic.ini`, `alembic/`, `scripts/`), `Makefile` (`migrate` + real `seed`), and `.github/workflows/ci.yml` (create `voc_test` database and pass `TEST_DATABASE_URL` to pytest) `[SCHM-01, SCHM-11, SCHM-12]`
- [ ] T010 Run [quickstart.md](./quickstart.md) verification (`ruff check .`, `pytest --cov` ≥ 60% against `voc_test` Postgres, `alembic check`, secret scan), update `docs/learning-log.md` (`ORM`, `migration`, `bcrypt`, `append-only trigger`), and prepare PR `[SCHM-01..12, AC-14]`
