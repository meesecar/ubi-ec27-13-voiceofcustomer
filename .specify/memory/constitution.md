<!--
SYNC IMPACT REPORT
==================
Version change: (template/unratified) → 1.0.0
Bump rationale: Initial ratification of the VoiceOfCustomer (UBI-EC27-13)
  constitution from AGENTS.md sections 3, 5, 6, and 8. MAJOR baseline (1.0.0)
  because it establishes binding governance where none previously existed.

Modified principles:
  - [PRINCIPLE_1_NAME] → I. Teaching Mode & Co-Building (NON-NEGOTIABLE)
  - [PRINCIPLE_2_NAME] → II. Test-First Development (NON-NEGOTIABLE)
  - [PRINCIPLE_3_NAME] → III. Fixed, Free, Local-First Stack
  - [PRINCIPLE_4_NAME] → IV. Hard Architectural & AI Safety Contracts
  - [PRINCIPLE_5_NAME] → V. Security, Data Hygiene & Change Control

Added sections:
  - Fixed Technology Stack & Hard Contracts
  - Development Workflow & Quality Gates

Removed sections:
  - None (all template sections populated)

Follow-up TODOs / deferred items:
  - TODO(EMBEDDING_BACKEND): AGENTS.md §3 locks Ollama `nomic-embed-text`,
    whereas voiceofcustomer-folders-and-deps.md §3 also lists
    `sentence-transformers`. This constitution enforces AGENTS.md §3 until
    explicitly amended.
  - Note: Remove this Sync Impact Report HTML comment before committing.
-->

# VoiceOfCustomer Constitution

## Core Principles

### I. Teaching Mode & Co-Building (NON-NEGOTIABLE)

The developer is a student learning full-stack, data, and AI engineering and
MUST be able to explain every file in a live 15-minute demo. Agents build
*with* the developer, never *for* them.

- Before each task, the agent MUST explain in 3 to 5 plain sentences what is
  being built, why it is needed, and which file it goes in.
- After each task, the agent MUST provide a 3-line recap and ask exactly ONE
  check question, then wait for the developer's answer before continuing.
- The agent MUST introduce at most one new concept at a time (for example:
  JWT, migration, embedding, tool calling) and show a tiny example first.
- The agent MUST execute at most one task per turn and MUST NOT generate many
  files at once.
- Whenever the developer asks "why", the agent MUST answer the question first
  before continuing work.
- Every newly introduced concept MUST be appended to `docs/learning-log.md` in
  two sentences (what it is, and where it was used).
- Every real design choice MUST be recorded in `docs/adr/NNN-title.md` with
  context, options, decision, and trade-off; the project MUST maintain at
  least 3 ADRs.

*Rationale*: A working codebase the student cannot explain fails the demo and
review objectives.

### II. Test-First Development (NON-NEGOTIABLE)

Every implementation task MUST follow the strict Test-Driven Development (TDD)
cycle: RED → GREEN → REFACTOR → COMMIT.

1. **RED**: Write the failing test first, run it, and show the failure output.
2. **GREEN**: Write the smallest implementation that makes the test pass, run
   it, and show the passing output.
3. **REFACTOR**: Clean up while keeping tests green, then run `ruff check` and
   the full test suite.
4. **COMMIT**: Make a small commit referencing the requirement ID, e.g.
   `feat(backend): approve endpoint returns 403 for handler [AC-05]`.

Additional non-negotiable testing rules:

- Implementation code MUST NOT be written before its failing test exists and
  has been observed failing.
- Existing tests MUST NOT be deleted or weakened to make them pass; if a test
  is wrong, the agent MUST explain why and ask the developer first.
- Automated tests MUST NOT require Ollama or internet access; LLM calls MUST
  be mocked and database tests MUST use a test PostgreSQL database.
- Backend line coverage MUST stay at **60% or higher** and MUST be reported
  after each feature.

*Rationale*: Test-first discipline guarantees verifiable behavior, satisfies
the backend coverage acceptance criterion, and keeps CI deterministic and
offline-safe.

### III. Fixed, Free, Local-First Stack

Technology choices listed in the Fixed Technology Stack section MUST NOT be
changed without explicit developer approval.

- No paid API key MAY be required to build, run, or test the application.
- AWS and cloud-only dependencies MUST NOT be introduced into the required
  runtime path.
- The entire application stack MUST start cleanly with `docker compose up`.
- Source code and artifacts MUST follow the mandated top-level layout:
  `frontend/`, `backend/`, `pipelines/`, `ai/`, `infra/`, `docs/`, `tests/`.

*Rationale*: Preserves reproducibility from a clean clone on a student laptop
with zero mandatory cost.

### IV. Hard Architectural & AI Safety Contracts

Core schemas, API surfaces, pipeline idempotency, RAG grounding, and agent
approval boundaries are hard contracts and MUST NOT be bypassed or silently
altered.

- **Idempotent single-command pipeline**: The data pipeline MUST run via a
  single command and MUST be safe to re-run without creating duplicates
  (upsert on `complaint_id`).
- **RAG grounding**: The RAG assistant MUST answer exclusively from retrieved
  context. When no relevant source is found, it MUST reply exactly:
  `"Not found in the available sources."`
- **Bounded agent with human-in-the-loop gate**: The Response Agent MUST use
  only the mandated tools, enforce a maximum of **8 steps** and a **60-second
  timeout**, and MAY only save plans with status `draft`.
- **Approval enforcement**: Only the backend approve endpoint MAY transition a
  response plan to status `ready_to_send`, and every status change MUST be
  recorded in `audit_log`.

*Rationale*: Enforces traceability, prevents fabricated answers and runaway
loops, and guarantees server-enforced human approval before simulated sending.

### V. Security, Data Hygiene & Change Control

Secrets, raw datasets, frontend configuration, and destructive actions are
governed by strict guardrails.

- Secrets MUST live only in `.env` (gitignored). Only `.env.example` with
  dummy placeholder values MAY be committed. Secrets MUST NEVER be printed,
  logged, or committed.
- Raw complaint datasets MUST NEVER be committed to Git. Only the committed
  sample `pipelines/data/sample/complaints_1k.csv` and the fetch script belong
  in version control.
- The frontend MUST read its API URL from `VITE_API_BASE_URL` and MUST NOT
  hard-code backend URLs.
- Before adding any dependency, changing the stack, deleting files,
  force-pushing, or taking any action that costs money, the agent MUST ask
  and receive explicit approval from the developer.

*Rationale*: Prevents credential leaks, keeps repository history clean and
reproducible, and keeps the developer in control of risky or costly actions.

## Fixed Technology Stack & Hard Contracts

### Approved Stack (`AGENTS.md` §3)

- **Frontend**: React + Vite + TypeScript, `react-router-dom`, `axios`,
  `recharts`
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, JWT
  (`python-jose`), `structlog`
- **Database**: PostgreSQL 16 + pgvector (Docker image
  `pgvector/pgvector:pg16`)
- **Pipeline**: `pandas` + `pyarrow`, local folders `data/bronze`,
  `data/silver`, `data/gold` (under `pipelines/data/`)
- **AI**: Ollama (`llama3.2:3b`, `nomic-embed-text`), LangChain, LangGraph
  *(see TODO(EMBEDDING_BACKEND) in the Sync Impact Report)*
- **Tooling**: `uv`, `pytest` + `pytest-cov`, `ruff`, `eslint`, Docker Compose,
  GitHub Actions
- **Repository folders**: `frontend/`, `backend/`, `pipelines/`, `ai/`,
  `infra/`, `docs/`, `tests/`

### Hard Interface & Schema Contracts (`AGENTS.md` §8)

- **PostgreSQL tables (9)**: `complaints`, `themes`, `complaint_themes`,
  `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`,
  `doc_chunks`
- **Minimum API endpoints (7)**:
  - `GET /health`
  - `POST /auth/token`
  - `GET /trends`
  - `GET /complaints`
  - `POST /chat`
  - `POST /responses/{complaint_id}/draft`
  - `POST /responses/{id}/approve`
- **Response Agent tools (4)**: `get_complaint(id)`, `find_similar(narrative)`,
  `search_guidelines(query)`, `save_plan(...)`
- **Agent limits**: maximum 8 steps, 60-second timeout, writes `draft` only
- **RAG fallback response**: `"Not found in the available sources."`
- **Frontend API base URL env var**: `VITE_API_BASE_URL`
- **Committed data sample**: `pipelines/data/sample/complaints_1k.csv` + fetch
  script

## Development Workflow & Quality Gates

- Every feature proceeds through Spec Kit artifacts before implementation
  code is written: constitution → specify → clarify → plan → tasks → implement.
- Every task MUST satisfy all of the following quality gates before being
  considered done:
  1. Failing test written first and observed failing (RED), then passing with
     minimal code (GREEN).
  2. `ruff check` passes with zero errors (and `eslint` passes for frontend
     changes).
  3. The full relevant test suite passes with no Ollama or internet dependency.
  4. Backend line coverage remains ≥ 60% and is reported after each feature.
  5. Pre-task explanation given, post-task 3-line recap and ONE check question
     answered by the developer.
  6. New concepts appended to `docs/learning-log.md`; real design decisions
     documented in `docs/adr/NNN-title.md`.
  7. Committed as a small, focused commit whose message includes the relevant
     requirement ID (e.g., `[FR-M01]`, `[AC-05]`).

## Governance

- This constitution supersedes conflicting informal practices across all specs,
  plans, tasks, reviews, and agent sessions. Operational day-to-day guidance
  lives in `AGENTS.md`.
- **Amendments**: Proposed amendments MUST be documented with rationale,
  approved explicitly by the developer, and applied via `/speckit-constitution`.
  Dependent specs, plans, and tasks that conflict with an amendment MUST be
  updated to stay compliant.
- **Versioning policy** (semantic versioning):
  - **MAJOR**: Backward-incompatible removal or redefinition of a core
    principle, hard contract, or fixed stack constraint.
  - **MINOR**: New principle or section added, or materially expanded
    governance guidance.
  - **PATCH**: Clarifications, wording improvements, typo fixes, and
    non-semantic refinements.
- **Compliance review**: Every `/speckit-plan`, `/speckit-analyze`, and pull
  request review MUST verify adherence to Principles I–V, especially
  teaching-mode pacing, test-first execution, coverage ≥ 60%, secret hygiene,
  and human-approval enforcement.

**Version**: 1.0.0 | **Ratified**: 2026-12-20 | **Last Amended**: 2026-12-20
