# Quickstart Validation Guide: `001-skeleton`

**Branch**: `001-skeleton` | **Date**: 2026-12-20 | **Spec**: [spec.md](./spec.md)

Use this guide after implementing `001-skeleton` to verify `AC-07`, `AC-08`, `AC-14`, and all `001-skeleton` success criteria.

## Prerequisites

- `git` and `gh` (installed)
- `uv` with Python 3.12 (installed)
- `docker` and `docker compose` plugin *(must be installed via `sudo apt` on Linux Mint 22.2 before running Compose checks)*
- `node` 22+ and `npm` (installed)
- Local port availability: `8000`, `5173` *(Postgres stays internal to the Compose network on `5432`; `11434` only needed if using Ollama)*

## Scenario 1: Clean-Clone Single-Command Startup (`AC-07`, `SC-001`, `SC-005`)

1. Copy `.env.example` to `.env` (and `frontend/.env.example` to `frontend/.env` if running Vite directly).
2. Confirm no real credentials were needed—placeholder values in `.env.example` are sufficient.
3. Start the stack:
   ```bash
   docker compose up --build -d
   ```
4. Check container status:
   ```bash
   docker compose ps
   ```
- **Expected outcome**: `postgres` reports `healthy`; `backend` and `frontend` report `running`; startup finishes well under 30 minutes on an 8 GB RAM laptop.

## Scenario 2: Health Check & Swagger UI (`SC-002`, User Story 2)

1. Query `GET /health` with a correlation header:
   ```bash
   curl -i -H "X-Request-ID: test-req-001" http://localhost:8000/health
   ```
   - **Expected**: HTTP `200`, header `X-Request-ID: test-req-001`, JSON body matching [health-api.yaml](./contracts/health-api.yaml) (`status: "ok"`, `database: "ok"`), response time < 2 s.
2. Verify structured JSON log contains `request_id: "test-req-001"`:
   ```bash
   docker compose logs --tail=20 backend
   ```
3. Open `http://localhost:8000/docs` and confirm `/health` appears with its response schema.
4. Simulate storage outage:
   ```bash
   docker compose stop postgres
   curl -i http://localhost:8000/health
   docker compose start postgres
   ```
   - **Expected**: HTTP `503` with `status: "degraded"`, `database: "unavailable"` while stopped; returns HTTP `200` once `postgres` recovers.

## Scenario 3: Restart Persistence (`SC-006`)

1. Restart the stack without removing volumes:
   ```bash
   docker compose down && docker compose up -d
   ```
2. Re-run `curl -sf http://localhost:8000/health`.
- **Expected**: Service returns HTTP `200` with zero manual repair steps and the `pgdata` volume remains intact.

## Scenario 4: Frontend Shell Reachability

1. Open `http://localhost:5173` in a browser (or run `curl -I http://localhost:5173`).
- **Expected**: HTTP `200` serving the baseline VoiceOfCustomer shell without hard-coded backend URLs.

## Scenario 5: Offline Unit Tests, Coverage & Linting (`AC-08`, `SC-003`)

1. Backend:
   ```bash
   cd backend && uv run ruff check . && uv run pytest --cov
   ```
2. Frontend:
   ```bash
   cd frontend && npm run lint && npm run build
   ```
3. Confirm `.github/workflows/ci.yml` passes all three jobs (`backend`, `frontend`, `docker-build`) on push and pull request.
- **Expected**: Zero lint errors, backend coverage ≥ 60%, zero dependency on Ollama or internet during tests, green CI run.

## Scenario 6: Secret & Data Hygiene Audit (`AC-14`, `SC-004`)

1. Confirm `.env` and `VoiceOfCustomer-Project-Pack.pdf` are ignored:
   ```bash
   git status --short
   ```
2. Confirm no secrets exist in Git history:
   ```bash
   git log -p | grep -iE "(gho_|ghp_|sk-|AKIA|PRIVATE KEY)" || echo "No secrets found."
   ```
- **Expected**: Neither `.env` nor the PDF is tracked; zero secrets match anywhere in history.

## Scenario 7: End-to-End Smoke Script

Run `bash tests/e2e/test_smoke.sh` (implemented during `001-skeleton` tasks) against the running stack.
- **Expected**: Exits `0` verifying `/health` returns `200` and frontend returns `200`.
