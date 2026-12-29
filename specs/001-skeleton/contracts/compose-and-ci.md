# Runtime & CI Contract: `001-skeleton`

## 1. Docker Compose Contract (`docker-compose.yml`)

| Service | Source / Image | Port Mapping | Profile | Persistent Volume | Depends On / Healthcheck |
|---------|----------------|--------------|---------|-------------------|--------------------------|
| `postgres` | `pgvector/pgvector:pg16` | internal `5432` only (no host bind by default) | default | `pgdata:/var/lib/postgresql/data` | `pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}`; mounts `infra/postgres/init.sql` to `/docker-entrypoint-initdb.d/init.sql:ro` |
| `backend` | `backend/Dockerfile` (`python:3.12-slim`) | `8000:8000` | default | none | `postgres` (`condition: service_healthy`); reads `.env`; sets `extra_hosts: ["host.docker.internal:host-gateway"]` for Linux host Ollama |
| `frontend` | `frontend/Dockerfile` (`node:22-alpine` → `nginx:alpine`) | `5173:80` | default | none | `backend`; reads build-time `VITE_API_BASE_URL` |
| `pipeline` | `pipelines/Dockerfile` | none | `pipeline` | `./pipelines/data:/app/data` | `postgres` (`condition: service_healthy`); one-shot, excluded from default `docker compose up` |
| `ollama` | `ollama/ollama:latest` | `11434:11434` | `llm` (optional) | `ollama_data:/root/.ollama` | none; opt-in via `docker compose --profile llm up` so default startup stays lightweight (`AC-07`) |

*Startup target*: `cp .env.example .env && docker compose up --build` completes in ≤ 30 min on an 8 GB RAM laptop (excluding optional Ollama image/models). *(If you need host access to Postgres port `5432`, add a gitignored `docker-compose.override.yml` locally.)*

## 2. Makefile Targets (`Makefile`)

| Target | Purpose |
|--------|---------|
| `make up` | Start default Compose services (`postgres`, `backend`, `frontend`, `ollama`) |
| `make down` | Stop services while preserving named volumes |
| `make test` | Run backend pytest suite (with coverage report) and pipeline tests |
| `make lint` | Run `ruff check` (backend/pipelines) and `eslint` (frontend) |
| `make pipeline` | Placeholder invocation for `docker compose --profile pipeline run --rm pipeline` |
| `make seed` | Placeholder invocation reserved for `002-schema` |

## 3. GitHub Actions CI Contract (`.github/workflows/ci.yml`)

- **Triggers**: `push` (all branches) and `pull_request` (targeting `main`).
- **Permissions**: minimum required (`contents: read`).
- **No paid secrets required**: uses CI-only dummy env values matching `.env.example`.

| Job | Runtime | Checks | Pass Gate |
|-----|---------|--------|-----------|
| `backend` | Python 3.12 + `uv`, `pgvector/pgvector:pg16` service container | `uv sync --locked`, `uv run ruff check .`, `uv run pytest --cov` (`fail_under = 60` in `backend/pyproject.toml`) | Exit 0 & coverage ≥ 60% |
| `frontend` | Node 22 + `npm ci` | `npm run lint` (`eslint`), `npm run build` | Exit 0 |
| `docker-build` | Docker Buildx | `docker compose config --quiet`, build `backend`, `frontend`, `pipelines` images | Exit 0 |

## 4. Secret & Data Hygiene Contract (`AC-14`)

- `.env` and `frontend/.env` are never committed or copied into Docker build contexts (enforced via `.gitignore` and `.dockerignore`).
- `VoiceOfCustomer-Project-Pack.pdf` remains ignored.
- CI checks never echo environment variable values.
