# Research & Technical Decisions: `001-skeleton`

**Branch**: `001-skeleton` | **Date**: 2026-12-20 | **Spec**: [spec.md](./spec.md)

All decisions below resolve the technical context for `001-skeleton` using only the locked stack in `AGENTS.md` §3, `voiceofcustomer-folders-and-deps.md`, and `voiceofcustomer-hld-and-timeline.md`. Zero external dependencies outside those lists are introduced.

## 1. Docker Compose Service Topology

- **Decision**: Define 5 services in root `docker-compose.yml`: `postgres` (`pgvector/pgvector:pg16`), `backend` (`backend/Dockerfile`), `frontend` (`frontend/Dockerfile`), `pipeline` (`pipelines/Dockerfile`, `profiles: [pipeline]`), and `ollama` (`ollama/ollama:latest`).
- **Rationale**: Matches `voiceofcustomer-hld-and-timeline.md` §2 and `voiceofcustomer-folders-and-deps.md` §6 while keeping `pipeline` one-shot/on-demand so `docker compose up` starts cleanly on an 8 GB RAM laptop (`AC-07`). `postgres` uses a named volume (`pgdata`) so repeated stops/starts preserve data (`SC-006`).
- **Alternatives considered**:
  - Single container combining backend + DB: rejected — violates tier separation and complicates `pgvector` upgrades.
  - Omitting `ollama` from Compose: rejected — `voiceofcustomer-folders-and-deps.md` §6 keeps `ollama` in Compose for clean-clone reviewer runs, while allowing host Ollama via `OLLAMA_BASE_URL`. *(Note: on low-RAM laptops, `ollama` can also be targeted via host URL without pulling models during the skeleton phase.)*

## 2. Backend Health Endpoint & DB Readiness Probe

- **Decision**: Expose `GET /health` via `backend/app/routers/health.py` executing a lightweight `SELECT 1` probe against PostgreSQL through SQLAlchemy 2 (`backend/app/db.py`). Return HTTP `200` with `{"status": "ok", "database": "ok", "timestamp": "..."}` when reachable, and HTTP `503` with `{"status": "degraded", "database": "unavailable", "timestamp": "..."}` when unreachable.
- **Rationale**: Directly satisfies `FR-004` and `SC-002` (< 2 s local response) and avoids false-positive readiness claims when Postgres is initializing or stopped.
- **Alternatives considered**:
  - Static `{"status": "ok"}` without DB probe: rejected — fails `spec.md` User Story 2 Scenario 2 (detecting unreachable storage).
  - Using separate `/live` and `/ready` endpoints in `001-skeleton`: deferred — `AGENTS.md` §8 specifies `GET /health` as the required contract; extra endpoints are unnecessary complexity here.

## 3. Structured JSON Logging & Request Correlation ID

- **Decision**: Configure `structlog` in `backend/app/logging.py` to emit JSON lines to stdout, paired with FastAPI HTTP middleware that reads `X-Request-ID` (or generates a UUID4 via stdlib `uuid`), binds `request_id` into `structlog.contextvars`, and echoes `X-Request-ID` on every response.
- **Rationale**: Satisfies `FR-006` and `UBI-EC27-13` §6.2 using only `structlog` (already in `voiceofcustomer-folders-and-deps.md` §3) and Python stdlib.
- **Alternatives considered**:
  - Custom `logging.Formatter`: rejected — `structlog` is already mandated by `AGENTS.md` §3.
  - OpenTelemetry tracing stack: rejected — adds unapproved dependencies and exceeds 8 GB RAM budget.

## 4. Global Error Schema & Exception Handling

- **Decision**: Register exception handlers in `backend/app/core/errors.py` (wired in `backend/app/main.py`) returning a uniform JSON envelope: `{"error": {"code": "...", "message": "...", "request_id": "..."}}`. Unhandled exceptions return HTTP `500` with a generic message while logging full context (excluding secrets) server-side.
- **Rationale**: Satisfies `FR-005` and prevents leaking stack traces, DSNs, or internal file paths.
- **Alternatives considered**:
  - FastAPI default error bodies: rejected — inconsistent across `HTTPException`, `RequestValidationError`, and uncaught exceptions.

## 5. Configuration Management & Secret Hygiene

- **Decision**: Use `pydantic-settings` (`BaseSettings`) in `backend/app/config.py` loading environment variables from the process environment (and optional local `.env` in dev). Commit only `.env.example` and `frontend/.env.example` with dummy placeholder values; `.gitignore` already excludes `.env`, `.env.*`, raw `pipelines/data/{bronze,silver,gold}/*`, `*.parquet`, and `VoiceOfCustomer-Project-Pack.pdf`.
- **Rationale**: Satisfies `FR-008`, `FR-009`, `AC-14`, and Constitution Principle V. Missing required settings fail fast at startup via Pydantic validation without printing secret values.
- **Alternatives considered**:
  - Manual `os.getenv` calls scattered across modules: rejected — harder to validate and document all required keys.

## 6. Offline Testing & Coverage Gate

- **Decision**: Use `pytest`, `pytest-cov`, and `httpx` (`TestClient`) in `backend/tests/`. Override database probe dependency or mock engine connection in unit tests so tests pass with zero network access and zero Ollama dependency; include optional integration marker when test Postgres is available in CI via a `pgvector/pgvector:pg16` service container. Enforce `--cov=app --cov-fail-under=60` once routes exist.
- **Rationale**: Satisfies Constitution Principle II (offline tests, ≥ 60% backend line coverage) and `FR-010`.
- **Alternatives considered**:
  - SQLite in-memory substitute for all DB tests: rejected — `AGENTS.md` §5 mandates mocking LLM and using a test Postgres DB for DB tests; SQLite diverges from PostgreSQL/pgvector.

## 7. GitHub Actions CI Workflow

- **Decision**: Create `.github/workflows/ci.yml` running on every `push` and `pull_request` with three jobs:
  1. **backend**: Python 3.12 + `uv`, `ruff check`, `pytest --cov=app --cov-fail-under=60` (with `pgvector/pgvector:pg16` service container)
  2. **frontend**: Node 22 + `npm ci`, `eslint`, `npm run build`
  3. **docker-build**: `docker compose config` validation + `docker build` for `backend/`, `frontend/`, and `pipelines/` images
- **Rationale**: Satisfies `FR-007`, `SC-003`, `AC-08`, and `voiceofcustomer-hld-and-timeline.md` §2.
- **Alternatives considered**:
  - Running `docker compose up` inside CI: deferred to `tests/e2e/test_smoke.sh` (heavier, slower); image builds + Compose syntax check + service-container tests keep CI fast and reliable.

## 8. Environment Prerequisites & Path Notes

- **Observed local environment**: `node`, `npm`, `git`, `gh`, `make`, and `ollama` are installed. **`docker` and `uv` are NOT yet installed** on this Linux Mint 22.2 host — the developer will need to install them before executing Compose / `uv` steps in `/speckit-implement`.
- **Reference doc path note**: The prompt referenced `docs/context/voiceofcustomer-folders-and-deps.md` and `docs/context/voiceofcustomer-hld-and-timeline.md`. In this repo, those files live at the root (`voiceofcustomer-folders-and-deps.md` and `voiceofcustomer-hld-and-timeline.md`); `docs/context/` does not exist. All planning references point to the actual repo-root paths.
- **Dependency conflict note (`TODO(EMBEDDING_BACKEND)`)**: Deferred to `008-rag`; `001-skeleton` does NOT install or use `sentence-transformers` or pull Ollama embedding models.
