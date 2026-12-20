# Research & Technical Decisions: `001-skeleton`

**Branch**: `001-skeleton` | **Date**: 2026-12-20 | **Spec**: [spec.md](./spec.md)

All decisions below resolve the technical context for `001-skeleton` using only the locked stack in `AGENTS.md` §3, `docs/context/voiceofcustomer-folders-and-deps.md`, and `docs/context/voiceofcustomer-hld-and-timeline.md`. Zero external dependencies outside those lists are introduced.

## 1. Docker Compose Service Topology

- **Decision**: Define 5 services in root `docker-compose.yml`: `postgres` (`pgvector/pgvector:pg16`), `backend` (`backend/Dockerfile`), `frontend` (`frontend/Dockerfile`), `pipeline` (`pipelines/Dockerfile`, `profiles: [pipeline]`), and `ollama` (`ollama/ollama:latest`, `profiles: [llm]`).
  - Do **not** publish Postgres port `5432` to the host by default (keeps the stack from clashing with any local Postgres; backend and pipeline talk to `postgres:5432` over the internal Compose network).
  - Add `extra_hosts: ["host.docker.internal:host-gateway"]` on `backend` so `OLLAMA_BASE_URL=http://host.docker.internal:11434` resolves on Linux Docker (Linux Mint 22.2) as well as macOS/Windows.
- **Rationale**: Matches `docs/context/voiceofcustomer-hld-and-timeline.md` §2 and `docs/context/voiceofcustomer-folders-and-deps.md` §6 while keeping default `docker compose up` fast and lightweight on an 8 GB RAM laptop (`AC-07`). Moving `ollama` into `profiles: [llm]` avoids pulling a multi-GB image before AI features start. `postgres` uses a named volume (`pgdata`) so repeated stops/starts preserve data (`SC-006`).
- **Alternatives considered**:
  - Single container combining backend + DB: rejected — violates tier separation and complicates `pgvector` upgrades.
  - Keeping `ollama` in the default Compose profile: rejected — adds multi-GB pull time and memory pressure to `AC-07` clean-clone runs on 8 GB laptops.
  - Publishing `5432:5432` unconditionally: rejected — clashes with any existing local Postgres service and isn't needed by containers inside Compose.

## 2. Backend Health Endpoint & DB Readiness Probe

- **Decision**: Expose `GET /health` via `backend/app/routers/health.py` executing a lightweight `SELECT 1` probe against PostgreSQL through SQLAlchemy 2 (`backend/app/db.py`). Return HTTP `200` with `{"status": "ok", "database": "ok", "timestamp": "..."}` when reachable, and HTTP `503` with `{"status": "degraded", "database": "unavailable", "timestamp": "..."}` when unreachable.
- **Rationale**: Directly satisfies `SKEL-04` and `SC-002` (< 2 s local response) and avoids false-positive readiness claims when Postgres is initializing or stopped.
- **Alternatives considered**:
  - Static `{"status": "ok"}` without DB probe: rejected — fails `spec.md` User Story 2 Scenario 2 (detecting unreachable storage).
  - Using separate `/live` and `/ready` endpoints in `001-skeleton`: deferred — `AGENTS.md` §8 specifies `GET /health` as the required contract; extra endpoints are unnecessary complexity here.

## 3. Structured JSON Logging & Request Correlation ID

- **Decision**: Configure `structlog` in `backend/app/logging.py` to emit JSON lines to stdout, paired with FastAPI HTTP middleware that reads `X-Request-ID` (or generates a UUID4 via stdlib `uuid`), binds `request_id` into `structlog.contextvars`, and echoes `X-Request-ID` on every response.
- **Rationale**: Satisfies `SKEL-06` and `UBI-EC27-13` §6.2 using only `structlog` (already in `docs/context/voiceofcustomer-folders-and-deps.md` §3) and Python stdlib.
- **Alternatives considered**:
  - Custom `logging.Formatter`: rejected — `structlog` is already mandated by `AGENTS.md` §3.
  - OpenTelemetry tracing stack: rejected — adds unapproved dependencies and exceeds 8 GB RAM budget.

## 4. Global Error Schema & Exception Handling

- **Decision**: Register exception handlers in `backend/app/core/errors.py` (wired in `backend/app/main.py`) returning a uniform JSON envelope: `{"error": {"code": "...", "message": "...", "request_id": "..."}}`. Unhandled exceptions return HTTP `500` with a generic message while logging full context (excluding secrets) server-side.
- **Rationale**: Satisfies `SKEL-05` and prevents leaking stack traces, DSNs, or internal file paths.
- **Alternatives considered**:
  - FastAPI default error bodies: rejected — inconsistent across `HTTPException`, `RequestValidationError`, and uncaught exceptions.

## 5. Configuration Management & Secret Hygiene

- **Decision**: Use `pydantic-settings` (`BaseSettings`) in `backend/app/config.py` loading environment variables from the process environment (and optional local `.env` in dev). Commit only `.env.example` and `frontend/.env.example` with dummy placeholder values; `.gitignore` already excludes `.env`, `.env.*`, raw `pipelines/data/{bronze,silver,gold}/*`, `*.parquet`, and `VoiceOfCustomer-Project-Pack.pdf`.
- **Rationale**: Satisfies `SKEL-08`, `SKEL-09`, `AC-14`, and Constitution Principle V. Missing required settings fail fast at startup via Pydantic validation without printing secret values.
- **Alternatives considered**:
  - Manual `os.getenv` calls scattered across modules: rejected — harder to validate and document all required keys.

## 6. Offline Testing & Coverage Gate

- **Decision**: Use `pytest`, `pytest-cov`, and `httpx` (in `dev` group, powering FastAPI `TestClient`) in `backend/tests/`. Override database probe dependency or mock engine connection in unit tests so tests pass with zero network access and zero Ollama dependency; include optional integration marker when test Postgres is available in CI via a `pgvector/pgvector:pg16` service container. Coverage target (`fail_under = 60`) is configured directly in `backend/pyproject.toml` under `[tool.coverage.report]`.
- **Rationale**: Satisfies Constitution Principle II (offline tests, ≥ 60% backend line coverage) and `SKEL-10`.
- **Alternatives considered**:
  - SQLite in-memory substitute for all DB tests: rejected — `AGENTS.md` §5 mandates mocking LLM and using a test Postgres DB for DB tests; SQLite diverges from PostgreSQL/pgvector.

## 7. GitHub Actions CI Workflow

- **Decision**: Create `.github/workflows/ci.yml` running on every `push` and `pull_request` with three jobs:
  1. **backend**: Python 3.12 + `uv`, `ruff check`, `pytest --cov=app --cov-fail-under=60` (with `pgvector/pgvector:pg16` service container)
  2. **frontend**: Node 22 + `npm ci`, `eslint`, `npm run build`
  3. **docker-build**: `docker compose config` validation + `docker build` for `backend/`, `frontend/`, and `pipelines/` images
- **Rationale**: Satisfies `SKEL-07`, `SC-003`, `AC-08`, and `docs/context/voiceofcustomer-hld-and-timeline.md` §2.
- **Alternatives considered**:
  - Running `docker compose up` inside CI: deferred to `tests/e2e/test_smoke.sh` (heavier, slower); image builds + Compose syntax check + service-container tests keep CI fast and reliable.

## 8. Environment Prerequisites & Closed Decisions

- **Local tooling**: `node`, `npm`, `git`, `gh`, `make`, `ollama`, and `uv` (installed during branch `001-skeleton` setup) are available. **Docker Engine + Compose plugin** still need to be installed via `sudo apt` on Linux Mint 22.2 before running Compose build/smoke checks.
- **Context doc paths**: Moved to `docs/context/voiceofcustomer-folders-and-deps.md` and `docs/context/voiceofcustomer-hld-and-timeline.md`; duplicate `voiceofcustomer-AGENTS.md` removed.
- **Embedding backend decision (CLOSED)**: Locked to Ollama `nomic-embed-text` via `langchain-ollama` in `docs/adr/001-embedding-backend.md` (no `sentence-transformers`).
