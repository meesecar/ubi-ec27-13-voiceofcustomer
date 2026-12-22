# Implementation Plan: Project Skeleton & Foundation (`001-skeleton`)

**Branch**: `001-skeleton` | **Date**: 2026-12-20 | **Spec**: [spec.md](./spec.md)

**Note**: Generated via `/speckit-plan` using the fixed stack in [AGENTS.md](../../AGENTS.md) §3, exact folder tree and dependency lists in [docs/context/voiceofcustomer-folders-and-deps.md](../../docs/context/voiceofcustomer-folders-and-deps.md), and architecture in [docs/context/voiceofcustomer-hld-and-timeline.md](../../docs/context/voiceofcustomer-hld-and-timeline.md). Zero dependencies outside those lists are introduced.

## Summary

Establish the runnable, tested, CI-verified foundation for VoiceOfCustomer (`UBI-EC27-13`): a Docker Compose stack (`postgres` with `pgvector:pg16` on the internal network, `backend` with Linux `host.docker.internal` mapping, `frontend`, one-shot `pipeline` profile, optional `ollama` under `profiles: [llm]`), a FastAPI service with `pydantic-settings`, `structlog` JSON logging + `X-Request-ID` middleware, uniform error handling, and a DB-probing `GET /health` endpoint, a minimal React + Vite + TypeScript shell reading `VITE_API_BASE_URL`, a `Makefile`, an end-to-end smoke script, and a GitHub Actions workflow (`ruff`, `pytest --cov`, `eslint`, Docker builds). Zero new dependencies outside `docs/context/voiceofcustomer-folders-and-deps.md` §§3–5 are introduced.

## Technical Context

**Language/Version**: Python 3.12 (backend & pipelines), TypeScript / Node 22 (frontend)

**Primary Dependencies** *(strictly from `docs/context/voiceofcustomer-folders-and-deps.md` §§3–5 — zero additions)*:
- **Backend** (`backend/pyproject.toml`): `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `psycopg[binary]`, `pydantic>=2`, `pydantic-settings`, `structlog` *(deferred from §3 until needed: `alembic`, `pgvector`, `python-jose[cryptography]`, `passlib[bcrypt]`, `python-multipart`, `httpx`, `langchain`, `langchain-core`, `langchain-ollama`, `langgraph`; embedding choice closed in `docs/adr/001-embedding-backend.md`)*
- **Frontend** (`frontend/package.json`): React + Vite + TypeScript template (`react`, `react-dom`), `react-router-dom`, `axios`, `recharts` *(only minimal shell used in `001-skeleton`)*
- **Pipelines** (`pipelines/pyproject.toml`): deferred until `003-pipeline` (minimal Dockerfile placeholder in `001-skeleton`)

**Dev Dependencies** *(strictly from `docs/context/voiceofcustomer-folders-and-deps.md` §§3–5)*:
- Backend: `httpx` (for FastAPI `TestClient`), `pytest`, `pytest-cov`, `ruff` *(deferred until needed: `pytest-asyncio`, `mypy`, `faker`)*
- Frontend: `eslint`, `@eslint/js`, `typescript-eslint`, `eslint-plugin-react-hooks`, `prettier`

**Storage**: PostgreSQL 16 + `pgvector` (`pgvector/pgvector:pg16` Docker image, named volume `pgdata`). `infra/postgres/init.sql` runs `CREATE EXTENSION IF NOT EXISTS vector;` only; domain tables belong to `002-schema`.

**Testing**: `pytest` + `pytest-cov` + `httpx` (`TestClient`) for backend (≥ 60% line coverage, offline-safe with mocked DB failures and optional Postgres service container in CI); `eslint` + `npm run build` for frontend; `tests/e2e/test_smoke.sh` for Compose smoke test.

**Target Platform**: Local Docker Compose on Linux/macOS (8 GB RAM laptop target); GitHub Actions Ubuntu runners for CI.

**Project Type**: Multi-service web application skeleton (presentation + application + data/AI tiers).

**Performance Goals**: `GET /health` responds in < 2 s locally (`SC-002`); clean-clone `docker compose up --build` completes in ≤ 30 min excluding optional model downloads (`AC-07`, `SC-001`).

**Constraints**: Zero paid API keys; zero AWS runtime dependencies; zero secrets in Git (`AC-14`); ask developer before installing any dependency (`AGENTS.md` §8, Constitution Principle V); TDD RED→GREEN→REFACTOR→COMMIT with teaching-mode pacing (max 1 task per turn).

**Scale/Scope**: `001-skeleton` only — 1 endpoint (`GET /health`), 1 baseline frontend shell, 0 domain tables, 0 RAG/agent code.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Design Gate (Before Phase 0)

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Teaching Mode & Co-Building (NON-NEGOTIABLE) | PASS | Plan supports small, single-task steps with concepts logged to `docs/learning-log.md` and ADRs recorded in `docs/adr/`. |
| II. Test-First Development (NON-NEGOTIABLE) | PASS | Every endpoint/middleware/handler task has failing pytest test first; tests run offline without Ollama/internet; CI enforces ≥ 60% line coverage. |
| III. Fixed, Free, Local-First Stack | PASS | Uses exact locked stack (FastAPI, SQLAlchemy 2, Postgres 16 + pgvector, React + Vite + TS, Docker Compose, GitHub Actions); no AWS, no paid keys. |
| IV. Hard Architectural & AI Safety Contracts | PASS | Does not alter or bypass any of the 9 tables, 7 endpoints, 4 agent tools, or RAG fallback; delivers `GET /health` foundation cleanly. |
| V. Security, Data Hygiene & Change Control | PASS | `.env` and `VoiceOfCustomer-Project-Pack.pdf` gitignored; `.env.example` dummy values only; no dependency added outside documented lists; developer approval required before installing packages during implementation. |

### Post-Design Re-Check (After Phase 1)

| Principle | Status | Verification |
|-----------|--------|--------------|
| I. Teaching Mode & Co-Building | PASS | Artifacts (`research.md`, `data-model.md`, `contracts/`, `quickstart.md`) decompose cleanly into bite-sized teachable tasks. |
| II. Test-First Development | PASS | `contracts/health-api.yaml` and `quickstart.md` define exact HTTP `200`/`503`/`500`, `X-Request-ID`, and coverage ≥ 60% assertions before code exists. |
| III. Fixed, Free, Local-First Stack | PASS | Zero extra packages, services, or cloud dependencies introduced. |
| IV. Hard Architectural & AI Safety Contracts | PASS | `infra/postgres/init.sql` only enables `pgvector` extension; schema/API/AI contracts reserved for `002-schema` onward. |
| V. Security, Data Hygiene & Change Control | PASS | `.dockerignore` and `.gitignore` rules captured in `contracts/compose-and-ci.md`; `research.md` explicitly notes local `docker` & `uv` must be installed by/with the developer. |

## Project Structure

### Documentation (this feature)

```text
specs/001-skeleton/
├── plan.md                      # This file (/speckit-plan output)
├── research.md                  # Phase 0 technical decisions
├── data-model.md                # Phase 1 runtime/wire models & env schema
├── quickstart.md                # Phase 1 validation scenarios
├── contracts/
│   ├── health-api.yaml          # OpenAPI 3.1 contract for GET /health & ErrorResponse
│   └── compose-and-ci.md        # Docker Compose, Makefile, CI & hygiene contract
├── checklists/
│   └── requirements.md          # Spec quality checklist (16/16 passed)
└── tasks.md                     # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root — exact match to `voiceofcustomer-folders-and-deps.md` §1)

Files created or populated during **`001-skeleton`** are marked `(001)`; all other folders remain as `.gitkeep` placeholders for later features.

```text
.github/
└── workflows/
    └── ci.yml                          # (001) ruff, pytest --cov, eslint, docker build
.specify/                               # Spec Kit (constitution, specs)
.env.example                            # (existing) dummy values only
.gitignore                              # (existing) excludes .env, raw data, PDF
Makefile                                # (001) up, down, test, lint, pipeline, seed
README.md                               # (001) minimal clean-clone setup & run steps
docker-compose.yml                      # (001) postgres, backend, frontend, pipeline, ollama

backend/
├── Dockerfile                          # (001) python:3.12-slim
├── .dockerignore                       # (001) exclude .env, .venv, tests, caches
├── pyproject.toml                      # (001) uv-managed, python 3.12, deps from §3 only
├── uv.lock                             # (001) locked once uv is installed & approved
├── app/
│   ├── __init__.py                     # (001)
│   ├── main.py                         # (001) FastAPI app, /health router, middleware, error handlers
│   ├── config.py                       # (001) pydantic-settings reading env/.env
│   ├── db.py                           # (001) SQLAlchemy 2 engine, session, check_db()
│   ├── logging.py                      # (001) structlog JSON + X-Request-ID middleware
│   ├── core/
│   │   ├── __init__.py                 # (001)
│   │   └── errors.py                   # (001) ErrorResponse schema + global handlers
│   ├── models/                         # (reserved for 002-schema)
│   ├── schemas/                        # (reserved for 002-schema+)
│   ├── routers/
│   │   ├── __init__.py                 # (001)
│   │   └── health.py                   # (001) GET /health
│   └── services/                       # (reserved for 006-read-api+)
├── alembic/versions/                   # (reserved for 002-schema)
├── scripts/                            # (reserved for 002-schema)
└── tests/
    ├── conftest.py                     # (001) TestClient + mocked/override DB probe fixtures
    ├── test_config_and_db.py           # (001) EnvironmentSettings validation + offline check_db()
    └── test_health.py                  # (001) 200 ok, 503 degraded, 500 error schema, X-Request-ID, JSON logs, /docs

frontend/
├── Dockerfile                          # (001) node:22-alpine -> nginx:alpine
├── .dockerignore                       # (001) exclude node_modules, .env, dist
├── package.json                        # (001) Vite React-TS + §5 deps (minimal use in 001)
├── vite.config.ts                      # (001)
├── tsconfig.json                       # (001)
├── index.html                          # (001)
├── .env.example                        # (existing) VITE_API_BASE_URL
├── eslint.config.js                    # (001) eslint + typescript-eslint + react-hooks
└── src/
    ├── main.tsx                        # (001)
    ├── App.tsx                         # (001) minimal shell reading VITE_API_BASE_URL
    ├── api/                            # (reserved for 007-frontend-core)
    ├── auth/                           # (reserved for 007-frontend-core)
    ├── components/                     # (reserved for 007-frontend-core)
    ├── pages/                          # (reserved for 007-frontend-core)
    └── styles/
        └── index.css                   # (001) minimal baseline styling

pipelines/
├── Dockerfile                          # (001) minimal python:3.12-slim placeholder for compose build
├── pyproject.toml                      # (001, optional stub or deferred to 003-pipeline)
├── data/{bronze,silver,gold,sample}/   # (existing .gitkeep)
└── tests/                              # (reserved for 003-pipeline)

ai/                                     # (reserved for 008-rag, 009-agent, 011-eval)
infra/
├── postgres/
│   └── init.sql                        # (001) CREATE EXTENSION IF NOT EXISTS vector;
└── ollama/                             # (reserved for pull_models.sh)
docs/
├── adr/                                # (ready for ADR-001..003)
├── learning-log.md                     # (existing)
└── screenshots/                        # (reserved for 012-docs)
tests/
└── e2e/
    └── test_smoke.sh                   # (001) compose health + frontend HTTP 200 smoke test
```

**Structure Decision**: Adopted the exact multi-service directory tree from `docs/context/voiceofcustomer-folders-and-deps.md` §1 and `docs/context/voiceofcustomer-hld-and-timeline.md` §4 (with root-level `docker-compose.yml` per `voiceofcustomer-folders-and-deps.md` §1, matching `docker compose up` from repo root per `AC-07`).

## Complexity Tracking

No Constitution Check violations. No complexity exemptions needed.
