---

description: "Streamlined TDD task list for 001-skeleton (14 cohesive tasks)"
---

# Tasks: Project Skeleton & Foundation (`001-skeleton`)

**Input**: Design documents from `/specs/001-skeleton/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md) (`Approved`), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/health-api.yaml](./contracts/health-api.yaml), [contracts/compose-and-ci.md](./contracts/compose-and-ci.md), [quickstart.md](./quickstart.md)

**Tests**: MANDATORY for application logic (TDD per `.specify/memory/constitution.md` Principle II and `AGENTS.md` §5). Test tasks appear before their matching implementation tasks and run offline without Ollama or internet access.

**Requirement Tags**: Every task is tagged with `SKEL-*` (this feature's spec IDs — distinct from assignment IDs `FR-M01`–`FR-M07`) and/or `AC-*` (`AC-07`, `AC-08`, `AC-14`).

## Format: `[ID] [P?] [Story?] Description with file path [SKEL/AC tags]`

---

## Phase 1: Setup & Lockfile (Shared Infrastructure)

- [X] T001 Initialize `backend/pyproject.toml` (Python 3.12, deps strictly from `docs/context/voiceofcustomer-folders-and-deps.md` §3, `httpx` in `dev`, `[tool.coverage.*]` with `fail_under = 60`), `backend/app/__init__.py`, and generate `backend/uv.lock` via `uv lock` `[SKEL-03, AC-07]`
- [X] T002 [P] Initialize `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/index.html`, and `frontend/eslint.config.js` using only dependencies from `docs/context/voiceofcustomer-folders-and-deps.md` §5 (ask developer before `npm install`), plus `backend/.dockerignore` and `frontend/.dockerignore` `[SKEL-03, SKEL-07, SKEL-09, AC-07, AC-08, AC-14]`

---

## Phase 2: Foundational — Config & DB Probe

- [X] T003 Write failing offline unit tests for missing/invalid env vars, secret-safe repr, and `check_db()` (`SELECT 1` ok vs connection error) in `backend/tests/test_config_and_db.py` `[SKEL-04, SKEL-08, SKEL-10, AC-14]`
- [ ] T004 Implement `backend/app/config.py` (`pydantic-settings` per `data-model.md` fields `EnvironmentSettings.POSTGRES_USER`, `EnvironmentSettings.POSTGRES_PASSWORD`, `EnvironmentSettings.POSTGRES_DB`, `EnvironmentSettings.DATABASE_URL`, `EnvironmentSettings.JWT_SECRET`, `EnvironmentSettings.JWT_EXPIRE_MINUTES`, `EnvironmentSettings.OLLAMA_BASE_URL`, `EnvironmentSettings.LLM_MODEL`, `EnvironmentSettings.EMBED_MODEL`, `EnvironmentSettings.LLM_PROVIDER`, `EnvironmentSettings.VITE_API_BASE_URL`, `EnvironmentSettings.CFPB_PRODUCTS`) and `backend/app/db.py` (SQLAlchemy 2 engine, session factory, `check_db()`) (depends on T003) `[SKEL-04, SKEL-08, AC-14]`

**Checkpoint**: Config validation and DB probe tested offline and passing.

---

## Phase 3: User Story 2 — Health Status & Diagnostics (P1)

**Goal**: Expose `GET /health` (`200 ok` / `503 degraded`), `structlog` JSON logging with `X-Request-ID`, and uniform error responses without leaking internals.

- [ ] T005 [US2] Write failing offline API & middleware tests matching `contracts/health-api.yaml` (`200 ok`, `503 degraded`, `500` error envelope with no stack trace/secrets, `X-Request-ID` echo, secret-free JSON logs, and `/docs` listing `/health`) in `backend/tests/conftest.py` and `backend/tests/test_health.py` `[SKEL-04, SKEL-05, SKEL-06, SKEL-10]`
- [ ] T006 [US2] Implement `backend/app/logging.py` (`structlog` JSON to stdout + `X-Request-ID` middleware per `data-model.md` fields `DiagnosticEntry.timestamp`, `DiagnosticEntry.level`, `DiagnosticEntry.event`, `DiagnosticEntry.request_id`, `DiagnosticEntry.method`, `DiagnosticEntry.path`, `DiagnosticEntry.status_code`, `DiagnosticEntry.duration_ms`) and `backend/app/core/__init__.py` + `backend/app/core/errors.py` (per `data-model.md` fields `ErrorResponse.error.code`, `ErrorResponse.error.message`, `ErrorResponse.error.request_id`) (depends on T005) `[SKEL-05, SKEL-06]`
- [ ] T007 [US2] Implement `backend/app/routers/__init__.py`, `backend/app/routers/health.py` (`GET /health` per `data-model.md` fields `ServiceHealthStatus.status`, `ServiceHealthStatus.database`, `ServiceHealthStatus.timestamp`), and wire everything in `backend/app/main.py` (depends on T004, T006) `[SKEL-04, SKEL-05, SKEL-06]`
- [ ] T008 [US2] Run `uv run ruff check .` and `uv run pytest --cov` in `backend/` and verify all offline tests pass with ≥ 60% coverage (depends on T007) `[SKEL-10, AC-08]`

**Checkpoint**: User Story 2 independently verified offline with ≥ 60% coverage.

---

## Phase 4: User Story 1 — Single-Command Application Startup (P1) 🎯 MVP

**Goal**: Single `docker compose up --build` command launching `postgres`, `backend`, and `frontend` (`pipeline` on profile `pipeline`, `ollama` on profile `llm`, no unconditional host port `5432`, Linux `host.docker.internal` mapping).

- [ ] T009 [P] [US1] Create baseline React shell in `frontend/src/main.tsx`, `frontend/src/App.tsx`, and `frontend/src/styles/index.css` reading `import.meta.env.VITE_API_BASE_URL` (zero hard-coded backend URL) `[SKEL-03, SKEL-08, AC-07]`
- [ ] T010 [P] [US1] Create `infra/postgres/init.sql` (`CREATE EXTENSION IF NOT EXISTS vector;`), `backend/Dockerfile`, `frontend/Dockerfile`, and `pipelines/Dockerfile` `[SKEL-01, SKEL-03, AC-07]`
- [ ] T011 [US1] Create `docker-compose.yml` (`postgres` internal `5432` only, `backend` with `extra_hosts: ["host.docker.internal:host-gateway"]`, `frontend`, `pipeline` on `profiles: [pipeline]`, `ollama` on `profiles: [llm]`) and `Makefile` (`up`, `down`, `test`, `lint`, `pipeline`, `seed`) per `contracts/compose-and-ci.md` (depends on T010) `[SKEL-01, SKEL-02, AC-07]`
- [ ] T012 [US1] Write and execute `tests/e2e/test_smoke.sh` against `docker compose up --build -d` (verifying `/health` `200`, `postgres` outage `503` recovery, frontend `200`, and restart preserving `pgdata`) *(requires Docker Engine installed on host)* (depends on T008, T009, T011) `[SKEL-01, SKEL-02, SKEL-04, AC-07]`

**Checkpoint**: MVP foundation starts cleanly via `docker compose up` and passes smoke test.

---

## Phase 5: User Stories 3 & 4 — CI Workflow & Secret Hygiene (P2)

- [ ] T013 [US3] Create `.github/workflows/ci.yml` (`backend`: `uv sync --locked` + `ruff check` + `pytest --cov`; `frontend`: `npm ci` + `npm run lint` + `npm run build`; `docker-build`: `docker compose config --quiet` + image builds) and verify CI turns green on the `001-skeleton` PR `[SKEL-07, AC-08]`
- [ ] T014 [US4] Run `quickstart.md` final checks (`.env`, `frontend/.env`, and PDF gitignored; `.env.example` placeholder-only; secret scan of `git log -p`; update `docs/learning-log.md` with concepts introduced) and verify `AC-07`, `AC-08`, `AC-14` before merging PR `[SKEL-08, SKEL-09, AC-07, AC-08, AC-14]`

---

## Dependencies & Execution Order

- **Phase 1 (T001–T002)** → **Phase 2 (T003–T004)** → **Phase 3 / US2 (T005–T008)** → **Phase 4 / US1 (T009–T012)** → **Phase 5 / US3 & US4 (T013–T014)**.
- Every runtime code module follows strict TDD (`T003 → T004`, `T005 → T006/T007`).
- Execute **one task per turn** in Teaching Mode (`AGENTS.md` §6).
