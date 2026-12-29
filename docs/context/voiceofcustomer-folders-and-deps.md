# VoiceOfCustomer — exact folder structure + dependencies

Local project folder: `~/Projects/voiceofcustomer/`

## 1. Folder tree

```
voiceofcustomer/
├── .github/
│   └── workflows/
│       └── ci.yml                      # ruff, pytest --cov, eslint, docker build
├── .specify/                           # Spec Kit output (constitution, spec, plan, tasks)
├── .env.example                        # dummy values only, committed
├── .env                                # real values, gitignored
├── .gitignore
├── Makefile                            # make up / pipeline / test / lint / seed
├── README.md
├── docker-compose.yml
│
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml                  # uv-managed, python 3.12
│   ├── uv.lock
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 0001_initial.py         # all tables, indexes, pgvector ext
│   ├── app/
│   │   ├── main.py                     # FastAPI app, routers, exception handler
│   │   ├── config.py                   # pydantic-settings, reads .env
│   │   ├── db.py                       # SQLAlchemy engine + session
│   │   ├── logging.py                  # structured JSON logs + request id middleware
│   │   ├── core/
│   │   │   ├── security.py             # JWT create/verify, password hashing
│   │   │   ├── deps.py                 # get_current_user, require_role("approver")
│   │   │   └── errors.py               # error schema + handlers
│   │   ├── models/                     # SQLAlchemy ORM
│   │   │   ├── complaint.py
│   │   │   ├── theme.py                # themes + complaint_themes
│   │   │   ├── response_plan.py
│   │   │   ├── user.py
│   │   │   ├── audit_log.py
│   │   │   ├── quality_check.py
│   │   │   ├── agent_run.py
│   │   │   └── doc_chunk.py            # pgvector column
│   │   ├── schemas/                    # Pydantic request/response
│   │   │   ├── auth.py
│   │   │   ├── trends.py
│   │   │   ├── complaints.py
│   │   │   ├── chat.py
│   │   │   └── responses.py
│   │   ├── routers/
│   │   │   ├── health.py               # GET /health
│   │   │   ├── auth.py                 # POST /auth/token
│   │   │   ├── trends.py               # GET /trends
│   │   │   ├── complaints.py           # GET /complaints, GET /complaints/{id}
│   │   │   ├── chat.py                 # POST /chat
│   │   │   ├── responses.py            # POST /responses/{complaint_id}/draft, POST /responses/{id}/approve, GET /responses?status=
│   │   │   └── quality.py              # GET /quality-checks
│   │   └── services/
│   │       ├── trends_service.py
│   │       ├── complaint_service.py
│   │       ├── chat_service.py         # calls ai.rag
│   │       ├── response_service.py     # calls ai.agent, enforces approval + audit
│   │       └── audit_service.py
│   ├── scripts/
│   │   └── seed.py                     # demo users (handler, approver), themes
│   └── tests/
│       ├── conftest.py                 # test DB, client, token fixtures
│       ├── test_auth.py                # 401 / 403
│       ├── test_trends.py
│       ├── test_complaints.py
│       ├── test_responses.py           # approval gate + audit_log
│       ├── test_chat.py
│       └── test_services.py
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   ├── .env.example                    # VITE_API_BASE_URL
│   └── src/
│       ├── main.tsx
│       ├── App.tsx                     # router + protected routes
│       ├── api/
│       │   ├── client.ts               # axios instance, base URL from env, JWT header
│       │   ├── trends.ts
│       │   ├── complaints.ts
│       │   ├── chat.ts
│       │   └── responses.ts
│       ├── auth/
│       │   ├── AuthContext.tsx
│       │   └── RequireRole.tsx
│       ├── components/
│       │   ├── Layout.tsx              # nav, role-aware links
│       │   ├── DataState.tsx           # loading / empty / error wrapper
│       │   ├── FilterBar.tsx
│       │   ├── TrendChart.tsx          # recharts
│       │   ├── ChatPanel.tsx           # answer + citations + step trace
│       │   └── PlanCard.tsx
│       ├── pages/
│       │   ├── LoginPage.tsx
│       │   ├── DashboardPage.tsx
│       │   ├── ExplorerPage.tsx
│       │   ├── WorkspacePage.tsx       # /workspace/:complaintId
│       │   └── ApprovalsPage.tsx
│       └── styles/
│           └── index.css
│
├── pipelines/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── run.py                          # single entrypoint: python run.py --products ... --from 2023-01
│   ├── fetch_cfpb.py                   # download CSV zip, write bronze
│   ├── bronze_to_silver.py             # typing, cleaning, 3-product filter
│   ├── silver_to_gold.py               # monthly_issue_trends, theme_summary
│   ├── quality.py                      # 5+ checks → quality_checks table
│   ├── theme_tagger.py                 # keyword rules + LLM on sample
│   ├── load_postgres.py                # upsert on complaint_id (idempotent)
│   ├── storage.py                      # LocalStorage / S3Storage adapter
│   ├── data/
│   │   ├── bronze/                     # gitignored except sample
│   │   ├── silver/
│   │   ├── gold/
│   │   └── sample/complaints_1k.csv    # committed
│   └── tests/
│       ├── test_cleaning.py
│       ├── test_quality.py
│       └── test_idempotent.py
│
├── ai/
│   ├── corpus/
│   │   ├── complaint_handling_guidelines.md   # you write this
│   │   ├── tone_guide.md                      # you write this
│   │   └── resolved_complaints_sample.md      # ~30 anonymised samples
│   ├── rag/
│   │   ├── ingest.py                   # chunk + embed + store in doc_chunks
│   │   ├── retriever.py                # top-k, metadata filter
│   │   ├── chain.py                    # prompt, answer-only-from-context, citations
│   │   └── prompts.py
│   ├── agent/
│   │   ├── graph.py                    # LangGraph state machine, step cap, timeout
│   │   ├── tools.py                    # get_complaint, find_similar, search_guidelines, save_plan
│   │   └── trace.py                    # store tool calls into agent_runs
│   ├── eval/
│   │   ├── questions.jsonl             # 15+ Qs, 3+ unanswerable
│   │   ├── run_eval.py
│   │   └── results.md
│   └── tests/
│       ├── test_tools.py
│       └── test_retriever.py
│
├── infra/
│   ├── postgres/
│   │   └── init.sql                    # CREATE EXTENSION vector
│   └── ollama/
│       └── pull_models.sh
│
├── docs/
│   ├── hld.md
│   ├── lld.md
│   ├── er_diagram.md                   # mermaid
│   ├── adr/
│   │   ├── 001-local-ollama-default.md
│   │   ├── 002-pgvector-not-separate-store.md
│   │   └── 003-pandas-pipeline-not-spark.md
│   ├── runbook.docx
│   ├── presentation.pptx
│   ├── screenshots/
│   └── theme_labels_50.csv             # hand-labelled set for AC-02
│
└── tests/
    └── e2e/
        └── test_smoke.sh               # compose up → /health → login → /trends
```

## 2. System tools (install once)

| Tool | Why | Install |
|------|-----|---------|
| Docker Desktop | compose stack | docker.com, then start it |
| Ollama | local LLM + embeddings | `brew install ollama` (Mac) or ollama.com installer |
| uv | Python 3.12 + deps | `brew install uv` or see docs.astral.sh/uv |
| Node 22+ and npm | frontend | nodejs.org |
| git + gh | repo + CI | `brew install gh` |
| Spec Kit (`specify`) | spec/plan/tasks | `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git` |
| GNU make | shortcuts | ships with Xcode CLT on Mac |

Ollama models (about 2.3 GB + 270 MB):
```
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

Python version: `uv python install 3.12`.

## 3. backend/pyproject.toml dependencies

```
[project]
requires-python = ">=3.12"
dependencies = [
  "fastapi",
  "uvicorn[standard]",
  "sqlalchemy>=2",
  "psycopg[binary]",
  "alembic",
  "pgvector",
  "pydantic>=2",
  "pydantic-settings",
  "python-jose[cryptography]",   # JWT
  "passlib[bcrypt]",             # password hashing
  "python-multipart",            # OAuth2 password form
  "structlog",                   # JSON logs
  "httpx",                       # calls to Ollama
  "langchain",
  "langchain-core",
  "langchain-ollama",
  "langgraph",
  "sentence-transformers",       # embeddings (or use Ollama embed via langchain-ollama)
]

[dependency-groups]
dev = ["pytest", "pytest-cov", "pytest-asyncio", "ruff", "mypy", "faker"]
```

## 4. pipelines/pyproject.toml dependencies

```
dependencies = [
  "pandas",
  "pyarrow",          # parquet
  "requests",
  "psycopg[binary]",
  "sqlalchemy>=2",
  "pydantic-settings",
  "typer",            # CLI flags for run.py
]
dev = ["pytest", "ruff"]
```
Optional if you want S3 adapter: `boto3`.

## 5. frontend/package.json dependencies

```
npm create vite@latest frontend -- --template react-ts
cd frontend
npm i react-router-dom axios recharts
npm i -D eslint @eslint/js typescript-eslint eslint-plugin-react-hooks prettier
```
Optional UI: `npm i tailwindcss @tailwindcss/vite` (fast responsive layout).

## 6. Docker images used in compose

| Service | Image |
|---------|-------|
| postgres | `pgvector/pgvector:pg16` |
| ollama | `ollama/ollama:latest` (or use host Ollama on Mac for speed) |
| backend | build from `backend/Dockerfile` (python:3.12-slim) |
| frontend | build from `frontend/Dockerfile` (node:22-alpine → nginx:alpine) |
| pipeline | build from `pipelines/Dockerfile`, `profiles: [pipeline]`, run on demand |

Note for Mac: Ollama inside Docker has no GPU access. Run Ollama on the host and point the backend at `http://host.docker.internal:11434`. Keep the ollama service in compose for the reviewer's clean-clone run.

## 7. .env.example

```
POSTGRES_USER=voc
POSTGRES_PASSWORD=change_me
POSTGRES_DB=voc
DATABASE_URL=postgresql+psycopg://voc:change_me@postgres:5432/voc
JWT_SECRET=change_me
JWT_EXPIRE_MINUTES=60
OLLAMA_BASE_URL=http://host.docker.internal:11434
LLM_MODEL=llama3.2:3b
EMBED_MODEL=nomic-embed-text
LLM_PROVIDER=ollama            # ollama | openai | anthropic (optional, needs key)
VITE_API_BASE_URL=http://localhost:8000
CFPB_PRODUCTS=Credit card,Mortgage,Checking or savings account
```

## 8. Bootstrap commands (in order)

```
mkdir -p ~/Projects/voiceofcustomer && cd ~/Projects/voiceofcustomer
git init
specify init --here          # pick Antigravity from the list
uv python install 3.12
mkdir backend && cd backend && uv init --python 3.12 && uv add <deps above> && cd ..
mkdir pipelines && cd pipelines && uv init --python 3.12 && uv add <deps above> && cd ..
npm create vite@latest frontend -- --template react-ts && cd frontend && npm i react-router-dom axios recharts && cd ..
ollama pull llama3.2:3b && ollama pull nomic-embed-text
```
