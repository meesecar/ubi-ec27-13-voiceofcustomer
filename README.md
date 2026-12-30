# VoiceOfCustomer (`UBI-EC27-13`)

VoiceOfCustomer analyzes public CFPB consumer complaints across three banking products to surface trends, tag root-cause themes, answer handler questions strictly from guideline documents (RAG), and draft response plans via an agent that require team-lead approval before being marked `ready_to_send`.

> **Status**: Feature `001-skeleton` (runnable foundation) is complete and merged to `main`. `GET /health`, Swagger UI (`/docs`), the baseline React shell, Docker Compose stack, smoke test, and GitHub Actions CI are live; schema, pipeline, auth, RAG, and agent features come next (`002-schema`–`012-docs`).

## Repository Layout

| Path | Purpose |
|------|---------|
| `backend/` | FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 backend (Python 3.12, `uv`) |
| `frontend/` | React + Vite + TypeScript frontend |
| `pipelines/` | Repeatable CFPB Bronze → Silver → Gold data pipeline (`pandas` + `pyarrow`) |
| `ai/` | RAG corpus/chain, LangGraph Response Agent, and evaluation set |
| `infra/` | PostgreSQL (`pgvector`) init SQL and Ollama helper scripts |
| `docs/` | Context docs (`docs/context/`), ADRs (`docs/adr/`), learning log, screenshots |
| `tests/` | End-to-end smoke checks |
| `.specify/` | Spec Kit constitution, templates, scripts, and active feature pointer |
| `specs/` | Spec-Driven Development artifacts (`spec.md`, `plan.md`, `tasks.md`) |

## Key Documents

- [AGENTS.md](./AGENTS.md) — fixed stack, Spec Kit workflow, TDD rules, and teaching mode
- [.specify/memory/constitution.md](./.specify/memory/constitution.md) — binding project principles (v1.0.0)
- [docs/adr/001-embedding-backend.md](./docs/adr/001-embedding-backend.md) — locked embedding choice (`nomic-embed-text` via Ollama)
- [specs/001-skeleton/spec.md](./specs/001-skeleton/spec.md) — completed `001-skeleton` specification

## Prerequisites

- Docker Engine + Docker Compose plugin
- `git` and `gh`
- `uv` (Python 3.12 package manager) — for local backend tests/lint
- `node` 22+ and `npm` — for local frontend dev/lint/build
- Ollama (optional for `001-skeleton`; needed for `008-rag` / `009-agent` with `llama3.2:3b` and `nomic-embed-text`)

## Quick Start (`AC-07`)

1. Copy the placeholder environment files (no real credentials or paid keys needed):

   ```bash
   cp .env.example .env
   cp frontend/.env.example frontend/.env
   ```

2. Build and start the default stack (`postgres`, `backend`, `frontend`):

   ```bash
   docker compose up --build -d
   ```

   *(Optional profiles: add `--profile llm` to start Ollama, or run `docker compose --profile pipeline run --rm pipeline` for the one-shot pipeline container. Postgres stays internal on port `5432` by default so it never clashes with a local database.)*

3. Verify the running services:
   - Backend health check: `http://localhost:8000/health` (`200 {"status":"ok","database":"ok",...}` with `X-Request-ID`)
   - Interactive API docs: `http://localhost:8000/docs`
   - Frontend shell: `http://localhost:5173`

4. Stop the stack while preserving the `pgdata` volume:

   ```bash
   docker compose down
   ```

   *(Avoid `docker compose down -v` unless you intend to delete the database volume.)*

## Tests, Linting & Smoke Check

```bash
# Backend offline tests (>= 60% coverage gate) and lint
cd backend && uv run ruff check . && uv run pytest --cov

# Frontend lint and production build
cd frontend && npm ci && npm run lint && npm run build

# End-to-end Docker Compose smoke test (requires .env and running stack)
bash tests/e2e/test_smoke.sh
```

`Makefile` shortcuts are also available (`make up`, `make down`, `make test`, `make lint`, `make pipeline`, `make seed`).

Never commit `.env`, real credentials, raw CFPB datasets, or confidential brief PDFs.

## Dataset Notice

No raw complaint dataset is committed to this repository. Pipeline scripts (added in `003-pipeline`) will fetch from the U.S. Consumer Financial Protection Bureau (CFPB) Consumer Complaint Database (`https://www.consumerfinance.gov/data-research/consumer-complaints/`); download date, source URL, and license details will be recorded here when ingested.
