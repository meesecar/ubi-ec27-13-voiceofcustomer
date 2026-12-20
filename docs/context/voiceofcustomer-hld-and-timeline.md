# VoiceOfCustomer — easy HLD + start timeline

## 1. The system in one sentence
A script loads CFPB complaints into Postgres, a FastAPI backend serves trends and complaints to a React app,
and an AI layer (RAG + a small agent) helps a handler draft a response that a team lead must approve.

## 2. Boxes and arrows

```
                    ┌──────────────────────────────────────────────┐
                    │  FRONTEND  (React + Vite, port 5173)         │
                    │  /login  /dashboard  /complaints             │
                    │  /workspace/:id (chat + draft)  /approvals   │
                    └───────────────┬──────────────────────────────┘
                                    │ REST/JSON + JWT bearer
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  BACKEND  (FastAPI, port 8000)                                          │
│  routers/   auth  trends  complaints  chat  responses  health           │
│  services/  trends_svc  complaint_svc  rag_svc  agent_svc  approval_svc │
│  core/      jwt, roles (user | approver), error schema, json logging    │
└──────┬───────────────────────────────┬──────────────────────┬──────────┘
       │ SQL                           │ embed / retrieve     │ LLM calls
       ▼                               ▼                      ▼
┌──────────────────┐        ┌─────────────────────┐   ┌──────────────────┐
│ POSTGRES+pgvector│        │  ai/                │   │ OLLAMA (local)   │
│ complaints       │◄──────►│  rag/   chunk,embed │   │ llama3.2:3b      │
│ themes           │        │         retrieve    │   │ nomic-embed-text │
│ complaint_themes │        │  agent/ LangGraph   │   └──────────────────┘
│ response_plans   │        │    get_complaint    │
│ users, audit_log │        │    find_similar     │
│ quality_checks   │        │    search_guidelines│
│ agent_runs       │        │    save_plan        │
│ doc_chunks(vec)  │        └─────────────────────┘
└────────▲─────────┘
         │ load Gold + Silver
┌────────┴────────────────────────────────────────────┐
│ PIPELINE  (python, one command)                     │
│  data/bronze/  raw CSV from CFPB                    │
│  data/silver/  cleaned parquet (typed, 3 products)  │
│  data/gold/    monthly_issue_trends, theme_summary  │
│  quality checks → quality_checks table              │
└─────────────────────────────────────────────────────┘

docker compose: postgres · backend · frontend · pipeline (one-shot) · ollama
GitHub Actions: ruff + pytest (cov ≥60%) + eslint + docker build
```

## 3. The four flows you must demo
1. **Load**: `make pipeline PRODUCTS="Credit card,Mortgage,Checking or savings account"` → bronze → silver → gold → Postgres. Re-run = same row count.
2. **Look**: manager logs in → dashboard charts call `GET /trends` → explorer calls `GET /complaints?issue=&state=`.
3. **Ask**: handler types a question → `POST /chat` → RAG returns answer + citations (doc, section) or "not found in the available sources".
4. **Draft → approve**: handler clicks Draft → `POST /responses/{id}/draft` → agent runs tools, saves plan as `draft`, stores trace → approver sees it in /approvals → `POST /responses/{id}/approve` (403 for non-approver) → status `ready_to_send`, audit_log row.

## 4. Repo layout
```
ubi-ec27-13-voiceofcustomer/
  frontend/      React Vite app
  backend/       FastAPI app, alembic/, tests/
  pipelines/     bronze_silver_gold.py, quality.py, fetch_cfpb.py
  ai/            rag/, agent/, corpus/ (guidelines.md, tone_guide.md, resolved_samples.md), eval/
  infra/         docker-compose.yml, Dockerfiles, .env.example
  docs/          hld.md, adr/001..003.md, runbook.docx, deck.pptx, screenshots/
  tests/         e2e smoke
  .github/workflows/ci.yml
```

## 5. Three ADRs to write (needed for 10 marks)
1. Local Ollama by default vs hosted API (chosen: Ollama, env override).
2. pgvector in the same Postgres vs separate vector DB (chosen: pgvector, one container).
3. Pandas/parquet pipeline vs Spark/Delta (chosen: pandas, 100k rows fits in memory).

## 6. Timeline — 20 Dec to 2 Jan (13 days, ~3–4 h weekday evenings, longer weekends)

| Day | Date | Goal | Done when |
|-----|------|------|-----------|
| 0 | Sat 20 Dec | Setup | Docker running, Ollama + 2 models pulled, GitHub repo created, CFPB CSV download started, Spec Kit constitution+spec written |
| 1 | Sun 21 | Pipeline + DB | compose up gives Postgres with schema; pipeline loads 10k sample bronze→silver→gold; 5 quality checks stored |
| 2 | Mon 22 | Full data | 100k rows for 3 products loaded, re-run shows no dups (AC-01); theme keyword tagger done |
| 3 | Tue 23 | Backend core | auth (JWT, 2 roles), /health, /trends, /complaints with pagination; 401/403 tests pass (AC-11) |
| 4 | Wed 24 | Backend rest | /responses draft+approve with audit_log; error schema; JSON logs; Swagger complete (AC-05, AC-10) |
| 5 | Thu 25 | Frontend 1 | login, dashboard with charts, explorer with filters; loading/empty/error states |
| 6 | Fri 26 | Frontend 2 | workspace with chat panel + approval queue; role-aware nav; 375/1280 px check |
| 7 | Sat 27 | RAG | write guidelines.md + tone_guide.md + 30 resolved samples; chunk, embed, retrieve, cite; "not found" path |
| 8 | Sun 28 | Agent | LangGraph agent with 4 tools, step cap, trace stored, only writes drafts (AC-13); hook to /responses/draft |
| 9 | Mon 29 | Evidence | hand-label 50 narratives, measure theme agreement (AC-02); 15-question eval set with 3 unanswerable, report hit rate (AC-06, AC-12) |
| 10 | Tue 30 | CI + quality | GitHub Actions green; coverage ≥60% (AC-09); ruff + eslint clean; clean-clone compose up timed (AC-07) |
| 11 | Wed 31 | Docs | runbook .docx from Spec Kit plan + ADRs + test results; README; screenshots |
| 12 | Thu 1 Jan | Deck + demo | 10-slide deck; 15-minute demo rehearsed twice; secrets scan of git history (AC-14) |
| 13 | Fri 2 Jan | Submit | buffer for anything that slipped |

Buffer rule: if a day slips, cut FR-G (good-to-have) items first; never cut an AC.
