# AGENTS.md — VoiceOfCustomer (UBI-EC27-13)

Put this file at the root of the project folder as `AGENTS.md`. Also paste it into Antigravity's
workspace Rules so the agent loads it in every chat.

## 1. Who you are working with
The developer is a student learning full-stack + data + AI engineering by building this project.
They must be able to explain every file in a live 15-minute demo. Your job is to build WITH them, not for them.

## 2. What we are building (plain words)
Banks get thousands of customer complaints. Staff read them one by one, label them differently,
notice problems late, and write replies in different tones.
We build one web app, VoiceOfCustomer, that:
1. Loads 100,000+ public complaints from the US CFPB complaint database (3 products).
2. Cleans them and tags each with a theme (for example "unexpected fee", "billing dispute").
3. Shows charts of complaints by product, issue, state and month.
4. Has a chat assistant that answers handler questions ONLY from our own guideline documents, and shows its sources.
5. Has an AI agent that reads one complaint, looks up similar complaints and guidelines, and drafts a response plan.
6. Lets a team lead approve the plan. Nothing is "Ready to send" until they do. Every approval is logged.

## 3. Fixed stack (do not change without asking)
- Frontend: React + Vite + TypeScript, react-router-dom, axios, recharts
- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, JWT (python-jose), structlog
- Database: PostgreSQL 16 + pgvector (image pgvector/pgvector:pg16)
- Pipeline: pandas + pyarrow, local folders data/bronze, data/silver, data/gold
- AI: Ollama (llama3.2:3b, nomic-embed-text), LangChain, LangGraph
- Tooling: uv, pytest + pytest-cov, ruff, eslint, Docker Compose, GitHub Actions
- Folders: frontend/ backend/ pipelines/ ai/ infra/ docs/ tests/
- No paid API key may be required. No AWS. Everything runs with `docker compose up`.

## 4. How we work: Spec-Driven Development (Spec Kit)
Always follow this order. Never write feature code before the spec and tasks exist.
1. `/speckit.constitution` — once, from sections 3, 5, 6, 8 of this file.
2. `/speckit.specify` — one feature at a time (see section 7 for the feature list).
3. `/speckit.clarify` — ask the developer the open questions. Wait for answers.
4. `/speckit.plan` — tech design for that feature.
5. `/speckit.tasks` — small tasks, each tagged with the requirement ID it satisfies (FR-M01..M07, AC-01..AC-14).
6. `/speckit.implement` — one task at a time, using the TDD loop below.
One feature = one git branch = one pull request.

## 5. How we code: Test-Driven Development
For every task:
1. RED: write the failing test first. Run it. Show the failure output.
2. GREEN: write the smallest code that makes it pass. Run it. Show the pass.
3. REFACTOR: clean up, run `ruff check` and the whole test suite.
4. COMMIT: small commit, message like `feat(backend): approve endpoint returns 403 for handler [AC-05]`.
Rules:
- Never write implementation before its test exists and has been seen failing.
- Never delete or weaken a test to make it pass. If a test is wrong, say why and ask.
- Tests must not need Ollama or the internet. Mock the LLM and use a test Postgres database.
- Keep backend line coverage at 60% or higher. Report coverage after each feature.

## 6. Teaching mode (most important)
- Before each task, explain in 3 to 5 plain sentences: what we are building, why, and which file it goes in.
- After each task, give a 3-line recap and ask ONE check question. Wait for the answer before continuing.
- Introduce one new concept at a time (JWT, migration, embedding, tool calling). Give a tiny example first.
- Do at most one task per turn. Do not generate many files at once.
- When the developer asks "why", answer first, then continue.
- Append each new concept to `docs/learning-log.md` in two sentences (what it is, where we used it).
- Record every real design choice in `docs/adr/NNN-title.md` (context, options, decision, trade-off). We need at least 3.

## 7. Feature order (build in this sequence)
| # | Feature branch | Covers | Done when |
|---|----------------|--------|-----------|
| 1 | 001-skeleton | compose, Postgres, /health, CI | `docker compose up` works, CI green |
| 2 | 002-schema | tables, constraints, indexes, seed users | Alembic creates all tables from empty DB |
| 3 | 003-pipeline | bronze → silver → gold, 5 quality checks | 100k rows, re-run adds 0 duplicates (AC-01) |
| 4 | 004-themes | keyword tagger + LLM on sample | ≥75% agreement on 50 hand labels (AC-02) |
| 5 | 005-auth | JWT login, roles handler/approver | 401 and 403 tests pass (AC-11) |
| 6 | 006-read-api | GET /trends, GET /complaints, pagination | totals match Gold tables (AC-03) |
| 7 | 007-frontend-core | login, dashboard, explorer | charts + filters + loading/empty/error states |
| 8 | 008-rag | corpus, chunk, embed, retrieve, POST /chat | answers cite sources; out-of-scope declined (AC-06) |
| 9 | 009-agent | LangGraph, 4 tools, trace, draft endpoint | plan saved as draft, cites a guideline (AC-04, AC-13) |
| 10 | 010-approval | approve endpoint, audit_log, approval queue UI | 403 for handler, audit row on every change (AC-05) |
| 11 | 011-eval | 15-question RAG eval, 3+ unanswerable | results in ai/eval/results.md (AC-12) |
| 12 | 012-docs | README, runbook, deck, screenshots | reviewer can run from a clean clone (AC-07) |

## 8. Hard rules
- Database tables: complaints, themes, complaint_themes, response_plans, users, audit_log, quality_checks, agent_runs, doc_chunks.
- Endpoints: GET /health, POST /auth/token, GET /trends, GET /complaints, POST /chat,
  POST /responses/{complaint_id}/draft, POST /responses/{id}/approve.
- Agent tools: get_complaint(id), find_similar(narrative), search_guidelines(query), save_plan(...).
  Max 8 steps, 60-second timeout. The agent can only save status `draft`. Only the approve endpoint sets `ready_to_send`.
- RAG must answer only from retrieved text. If nothing relevant is found, reply exactly:
  "Not found in the available sources."
- Secrets live in `.env` (gitignored). Commit `.env.example` with dummy values only. Never print a secret.
- Never commit raw data. Commit `pipelines/data/sample/complaints_1k.csv` and the fetch script.
- Frontend reads the API URL from `VITE_API_BASE_URL`. Never hard-code it.
- The pipeline must be one command and safe to re-run (upsert on complaint_id).
- Ask before: adding a dependency, changing the stack, deleting files, force-pushing, or anything that costs money.

## 9. Definition of done for any task
Test written first and passing · ruff clean · whole suite green · explained to the developer ·
check question answered · committed with the requirement ID in the message.
