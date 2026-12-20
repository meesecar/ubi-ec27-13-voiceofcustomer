# VoiceOfCustomer (`UBI-EC27-13`)

VoiceOfCustomer analyzes public CFPB consumer complaints across three banking products to surface trends, tag root-cause themes, answer handler questions strictly from guideline documents (RAG), and draft response plans via an agent that require team-lead approval before being marked `ready_to_send`.

> **Status**: Feature `001-skeleton` (foundation) is currently in planning/setup on branch `001-skeleton`. No application endpoints or UI screens are implemented yet.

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
- [specs/001-skeleton/spec.md](./specs/001-skeleton/spec.md) — current feature specification

## Prerequisites (for local development)

- `git` and `gh`
- `uv` (Python 3.12 package manager)
- `node` 22+ and `npm`
- Docker Engine + Docker Compose plugin
- Ollama (optional for `001-skeleton`; needed for `008-rag` / `009-agent` with `llama3.2:3b` and `nomic-embed-text`)

## Configuration

Copy placeholder templates before running the stack once `001-skeleton` is implemented:

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env
```

Never commit `.env`, real credentials, raw CFPB datasets, or confidential brief PDFs.

## Dataset Notice

No raw complaint dataset is committed to this repository. Pipeline scripts (added in `003-pipeline`) will fetch from the U.S. Consumer Financial Protection Bureau (CFPB) Consumer Complaint Database (`https://www.consumerfinance.gov/data-research/consumer-complaints/`); download date, source URL, and license details will be recorded here when ingested.
