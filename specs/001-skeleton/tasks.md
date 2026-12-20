---

description: "Actionable TDD task list for 001-skeleton"
---

# Tasks: Project Skeleton & Foundation (`001-skeleton`)

**Input**: Design documents from `/specs/001-skeleton/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/health-api.yaml](./contracts/health-api.yaml), [contracts/compose-and-ci.md](./contracts/compose-and-ci.md), [quickstart.md](./quickstart.md)

**Tests**: MANDATORY (TDD is non-negotiable per `.specify/memory/constitution.md` Principle II and `AGENTS.md` §5). Every test task MUST be written and observed failing (RED) before its matching implementation task (GREEN). All tests MUST run offline with zero Ollama or internet access.

**Requirement Tags**: Every task is tagged with the `FR-*` and/or `AC-*` ID(s) it satisfies.

**Organization**: Grouped into Setup, Foundational, one phase per user story (P1 stories first, ordered so US2 supplies the `/health` contract consumed by US1's Compose healthcheck and smoke script), and Polish. Execute **one task per turn** in Teaching Mode (`AGENTS.md` §6).

## Format: `[ID] [P?] [Story?] Description with file path [FR/AC tags]`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`, `[US2]`, `[US3]`, `[US4]`) — used on user story phases only
- **Host Prerequisites**: Developer approval is required before installing packages (`AGENTS.md` §8). `docker` and `uv` must be installed on this host before running Compose/`uv` execution tasks.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize project manifests, ignore files, and linters using **only** dependencies listed in `voiceofcustomer-folders-and-deps.md` §§3–5.

- [X] T001 Initialize `backend/pyproject.toml` (Python 3.12, `uv`-managed, dependencies strictly from `voiceofcustomer-folders-and-deps.md` §3 — ask developer before installing) and create `backend/app/__init__.py` `[FR-003, AC-07]`
- [ ] T002 [P] Initialize `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, and `frontend/index.html` using dependencies strictly from `voiceofcustomer-folders-and-deps.md` §5 (ask developer before installing) `[FR-003, AC-07]`
- [ ] T003 [P] Create `backend/.dockerignore` and `frontend/.dockerignore` excluding `.env`, `.env.*`, `.git`, caches, `.venv`, `node_modules`, `dist`, and test artifacts `[FR-009, AC-14]`
- [ ] T004 [P] Create `frontend/eslint.config.js` configuring `eslint`, `@eslint/js`, `typescript-eslint`, and `eslint-plugin-react-hooks` (with `dist/` and `node_modules/` ignored) `[FR-007, AC-08]`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Externalized settings validation and PostgreSQL connectivity helper required before backend endpoints or Compose checks can run.

**⚠️ CRITICAL**: Write each test task first and verify it fails before writing its implementation.

- [ ] T005 Write failing unit tests for missing/invalid env vars and secret-safe representation in `backend/tests/test_config.py` `[FR-008, FR-010, AC-14]`
- [ ] T006 Implement `backend/app/config.py` (`pydantic-settings` `BaseSettings` reading env/`.env`) defining all fields per `data-model.md`: `EnvironmentSettings.POSTGRES_USER`, `EnvironmentSettings.POSTGRES_PASSWORD`, `EnvironmentSettings.POSTGRES_DB`, `EnvironmentSettings.DATABASE_URL`, `EnvironmentSettings.JWT_SECRET`, `EnvironmentSettings.JWT_EXPIRE_MINUTES`, `EnvironmentSettings.OLLAMA_BASE_URL`, `EnvironmentSettings.LLM_MODEL`, `EnvironmentSettings.EMBED_MODEL`, `EnvironmentSettings.LLM_PROVIDER`, `EnvironmentSettings.VITE_API_BASE_URL`, and `EnvironmentSettings.CFPB_PRODUCTS` (depends on T005) `[FR-008, AC-14]`
- [ ] T007 Write failing offline unit tests for `check_db()` returning `True` when `SELECT 1` succeeds and `False` on connection error (mocked SQLAlchemy engine) in `backend/tests/test_db.py` `[FR-004, FR-010]`
- [ ] T008 Implement `backend/app/db.py` with SQLAlchemy 2 engine, session factory, and `check_db()` executing `SELECT 1` (depends on T006, T007) `[FR-004]`

**Checkpoint**: Configuration loading and DB readiness helper are tested and ready.

---

## Phase 3: User Story 2 - Health Status & Diagnostic Visibility (Priority: P1)

**Goal**: Expose `GET /health` with live DB readiness (`200 ok` / `503 degraded`), structured JSON logging with `X-Request-ID` correlation, and uniform error responses without leaking internals.

**Independent Test**: Run `backend/tests/` offline to prove `200`, `503`, `500` error schema, `X-Request-ID` echoing, secret-free JSON logs, and `/docs` listing `/health` with ≥ 60% line coverage.

### Tests for User Story 2 (Write FIRST — must FAIL before implementation)

- [ ] T009 [P] [US2] Write failing unit tests for `structlog` JSON output to stdout, `X-Request-ID` generation/echoing, and secret redaction in `backend/tests/test_logging.py` `[FR-006, FR-010]`
- [ ] T010 [P] [US2] Write failing unit tests for uniform error envelope on HTTP errors, validation errors, and uncaught exceptions (verifying no stack trace/secret leakage) in `backend/tests/test_errors.py` `[FR-005, FR-010]`
- [ ] T011 [P] [US2] Write failing API contract tests matching `contracts/health-api.yaml` (`200 ok`, `503 degraded`, `500` error envelope, `X-Request-ID` header, and `/docs` schema check) in `backend/tests/conftest.py` and `backend/tests/test_health.py` `[FR-004, FR-005, FR-006, FR-010]`

### Implementation for User Story 2

- [ ] T012 [US2] Implement `backend/app/logging.py` configuring `structlog` JSON lines to stdout and `X-Request-ID` middleware per `data-model.md` fields `DiagnosticEntry.timestamp`, `DiagnosticEntry.level`, `DiagnosticEntry.event`, `DiagnosticEntry.request_id`, `DiagnosticEntry.method`, `DiagnosticEntry.path`, `DiagnosticEntry.status_code`, and `DiagnosticEntry.duration_ms` (depends on T009) `[FR-006]`
- [ ] T013 [US2] Implement `backend/app/core/__init__.py` and `backend/app/core/errors.py` with `ErrorResponse` schema and global exception handlers per `data-model.md` fields `ErrorResponse.error.code`, `ErrorResponse.error.message`, and `ErrorResponse.error.request_id` (depends on T010, T012) `[FR-005]`
- [ ] T014 [US2] Implement `backend/app/routers/__init__.py` and `backend/app/routers/health.py` (`GET /health` per `contracts/health-api.yaml`) per `data-model.md` fields `ServiceHealthStatus.status`, `ServiceHealthStatus.database`, and `ServiceHealthStatus.timestamp` (depends on T008, T011) `[FR-004]`
- [ ] T015 [US2] Create `backend/app/main.py` wiring FastAPI app, `structlog` + `X-Request-ID` middleware, global exception handlers, and the `/health` router (depends on T012, T013, T014) `[FR-004, FR-005, FR-006]`
- [ ] T016 [US2] Run `ruff check` and `pytest --cov=app --cov-fail-under=60` in `backend/` and confirm all offline tests pass with ≥ 60% line coverage (depends on T015) `[FR-010, AC-08]`

**Checkpoint**: User Story 2 is independently complete and verified offline.

---

## Phase 4: User Story 1 - Single-Command Application Startup (Priority: P1) 🎯 MVP

**Goal**: Provide a single `docker compose up --build` command that launches `postgres` (`pgvector:pg16`), `backend`, `frontend`, and `ollama`, plus the on-demand `pipeline` profile, with persistent storage and a smoke test.

**Independent Test**: Copy `.env.example` to `.env`, run `docker compose up --build -d`, and run `tests/e2e/test_smoke.sh` to confirm `GET /health` returns `200`, frontend returns `200`, and restart preserves `pgdata`.

### Tests for User Story 1 (Write FIRST — must FAIL before stack is up)

- [ ] T017 [US1] Write failing end-to-end smoke test script in `tests/e2e/test_smoke.sh` checking `GET /health` HTTP `200`, `postgres` outage `503` recovery, and frontend HTTP `200` on port `5173` `[FR-001, FR-002, FR-004, AC-07]`

### Implementation for User Story 1

- [ ] T018 [P] [US1] Create `infra/postgres/init.sql` running `CREATE EXTENSION IF NOT EXISTS vector;` `[FR-001, FR-003, AC-07]`
- [ ] T019 [P] [US1] Create `backend/Dockerfile` (`python:3.12-slim`) installing locked deps and serving FastAPI on port `8000` `[FR-001, AC-07]`
- [ ] T020 [P] [US1] Create minimal baseline React shell in `frontend/src/main.tsx`, `frontend/src/App.tsx`, and `frontend/src/styles/index.css` reading `import.meta.env.VITE_API_BASE_URL` (zero hard-coded backend URL) `[FR-003, FR-008, AC-07]`
- [ ] T021 [P] [US1] Create `frontend/Dockerfile` (`node:22-alpine` build stage → `nginx:alpine` serving port `80`) `[FR-001, AC-07]`
- [ ] T022 [P] [US1] Create minimal `pipelines/Dockerfile` (`python:3.12-slim`) placeholder for the on-demand `pipeline` profile `[FR-001, FR-003, AC-07]`
- [ ] T023 [US1] Create `docker-compose.yml` defining `postgres`, `backend`, `frontend`, `pipeline` (`profiles: [pipeline]`), and `ollama` with healthchecks and named volumes per `contracts/compose-and-ci.md` (depends on T018, T019, T021, T022) `[FR-001, FR-002, AC-07]`
- [ ] T024 [P] [US1] Create `Makefile` with `up`, `down`, `test`, `lint`, `pipeline`, and `seed` targets per `contracts/compose-and-ci.md` (depends on T023) `[FR-001, FR-002, AC-07]`
- [ ] T025 [US1] Run `docker compose up --build -d` and execute `bash tests/e2e/test_smoke.sh` (verifying `T017` turns GREEN and restart preserves `pgdata`) (depends on T017, T020, T023) `[FR-001, FR-002, AC-07]`

**Checkpoint**: User Stories 1 and 2 work together end-to-end from a single Compose command.

---

## Phase 5: User Story 3 - Automated Quality Verification on Every Change (Priority: P2)

**Goal**: Automatically run `ruff`, `pytest --cov=app --cov-fail-under=60`, `eslint`, frontend build, Compose validation, and Docker image builds on every push and pull request.

**Independent Test**: Run `tests/e2e/test_ci_local.sh` locally and push the branch to confirm all three CI jobs pass in GitHub Actions.

### Tests for User Story 3 (Write FIRST)

- [ ] T026 [US3] Write local CI parity verification script in `tests/e2e/test_ci_local.sh` validating `docker compose config --quiet`, `ruff check`, `pytest --cov=app --cov-fail-under=60`, `npm run lint`, and `npm run build` `[FR-007, AC-08]`

### Implementation for User Story 3

- [ ] T027 [US3] Create `.github/workflows/ci.yml` defining `backend`, `frontend`, and `docker-build` jobs per `contracts/compose-and-ci.md` (depends on T016, T023, T026) `[FR-007, AC-08]`

**Checkpoint**: Every push and pull request automatically runs lint, tests with coverage, frontend build, and Docker builds.

---

## Phase 6: User Story 4 - Safe Environment Configuration & Zero Secrets (Priority: P2)

**Goal**: Ensure every required configuration key is documented with dummy values only, `.env` and `VoiceOfCustomer-Project-Pack.pdf` stay untracked, and zero secrets exist anywhere in Git history.

**Independent Test**: Run the secret and ignore hygiene check script across working tree and Git history with zero findings.

### Tests for User Story 4 (Write FIRST)

- [ ] T028 [US4] Write and run a secret/ignore hygiene check in `tests/e2e/test_hygiene.sh` verifying `.env`, `frontend/.env`, and `VoiceOfCustomer-Project-Pack.pdf` are gitignored, `.env.example` covers all `EnvironmentSettings` keys with dummy values only, and `git log -p` has zero secret patterns `[FR-008, FR-009, AC-14]`

### Implementation for User Story 4

- [ ] T029 [US4] Update `.gitignore`, `.env.example`, or `frontend/.env.example` only if `T028` reports any gap, then re-run `tests/e2e/test_hygiene.sh` until GREEN (depends on T028) `[FR-008, FR-009, AC-14]`

**Checkpoint**: Zero secrets or raw datasets exist in repository files or history.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Documentation, learning log, and final `quickstart.md` validation across all stories.

- [ ] T030 [P] Create minimal clean-clone setup `README.md` documenting host prerequisites (`docker`, `uv`), `.env` setup, `docker compose up`, `GET /health`, `/docs`, and test commands `[FR-002, AC-07]`
- [ ] T031 [P] Append two-sentence entries for every new concept introduced in `001-skeleton` (e.g., `pydantic-settings`, `structlog`, Docker Compose healthchecks, GitHub Actions) to `docs/learning-log.md` `[FR-003]`
- [ ] T032 Run all validation scenarios in `specs/001-skeleton/quickstart.md`, confirm clean-clone startup ≤ 30 min on 8 GB RAM target, confirm GitHub Actions CI passes on the pushed branch, and remove the temporary Sync Impact Report comment from `.specify/memory/constitution.md` before final commit `[AC-07, AC-08, AC-14]`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup, T001–T004)**: No dependencies — start here.
- **Phase 2 (Foundational, T005–T008)**: Depends on T001 (backend `pyproject.toml`). Blocks US2 and US1 backend work.
- **Phase 3 (US2 — Health & Diagnostics, T009–T016)**: Depends on Phase 2. Runs before US1 so Docker Compose healthchecks and `test_smoke.sh` exercise the real `/health` endpoint.
- **Phase 4 (US1 — Single-Command Startup, T017–T025)**: Depends on T002, T003, T004 (frontend setup & dockerignore) and T015 (backend app entrypoint).
- **Phase 5 (US3 — CI Workflow, T026–T027)**: Depends on T016 (backend tests/lint), T004 (frontend lint), and T023 (`docker-compose.yml`).
- **Phase 6 (US4 — Config & Secret Hygiene, T028–T029)**: Can run independently after Phase 2 (`config.py` defines canonical env keys) or after Phase 5 before pushing.
- **Phase 7 (Polish, T030–T032)**: Depends on all desired stories completing.

### Within Each Phase (Strict TDD Order)

- Test tasks (`T005`, `T007`, `T009`, `T010`, `T011`, `T017`, `T026`, `T028`) MUST be written and observed failing (RED) before their corresponding implementation tasks (GREEN).
- At most **one task per turn** in Teaching Mode (`AGENTS.md` §6), with pre-task explanation, post-task 3-line recap, and one check question.

### Parallel Opportunities

- Phase 1: `T002`, `T003`, `T004` touch separate files and can run in parallel with/after `T001`.
- Phase 3 (US2): `T009`, `T010`, `T011` can be drafted independently as separate test modules.
- Phase 4 (US1): `T018`, `T019`, `T020`, `T021`, `T022` touch independent files/services before `T023` composes them.
- Phase 7: `T030` and `T031` can run in parallel before final validation `T032`.

## Implementation Strategy

### MVP First (Phases 1–4: US2 + US1)

1. Complete Setup (`T001`–`T004`) and Foundational (`T005`–`T008`).
2. Complete US2 (`T009`–`T016`) — verified offline with ≥ 60% coverage.
3. Complete US1 (`T017`–`T025`) — single-command Compose stack passes `test_smoke.sh`.
4. **Stop & Validate** before moving to CI (`US3`), hygiene audit (`US4`), and Polish (`T030`–`T032`).

### Notes

- Every task maps to at least one `FR-*` or `AC-*` tag for runbook traceability.
- Never add dependencies outside `voiceofcustomer-folders-and-deps.md` §§3–5.
- Mark tasks `[X]` in this file as each one passes REFACTOR + check question + commit.
