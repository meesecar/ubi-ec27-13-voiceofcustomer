# ADR-001: Use Ollama `nomic-embed-text` as the Default Embedding Backend

- **Status**: Accepted
- **Date**: 2026-12-20
- **Closes**: `TODO(EMBEDDING_BACKEND)` in `.specify/memory/constitution.md` and `backend/pyproject.toml`

## Context

Two project reference documents disagreed on how text embeddings should be generated for RAG (`008-rag`):
- `AGENTS.md` §3 locks **Ollama** (`llama3.2:3b`, `nomic-embed-text`).
- `docs/context/voiceofcustomer-folders-and-deps.md` §3 lists `sentence-transformers` with a note allowing Ollama embeddings via `langchain-ollama` instead.

We need one clear decision before installing dependencies so the Docker image stays small on an 8 GB RAM laptop (`AC-07`) and tests stay simple.

## Options Considered

1. **Ollama `nomic-embed-text` (via `langchain-ollama`)**
   - Pros: Matches `AGENTS.md` §3; ~270 MB model; no PyTorch/CUDA wheels inside the backend Docker image; single AI runtime for both chat LLM and embeddings.
   - Cons: Requires Ollama running locally (or on host) when executing RAG ingestion/queries.
2. **`sentence-transformers` (e.g. `all-MiniLM-L6-v2`) inside the backend container**
   - Pros: Runs directly in Python without an Ollama call for embeddings.
   - Cons: Adds heavy PyTorch + Transformers dependencies (hundreds of MB to GBs in image size and build time) and splits AI inference across two runtimes.
3. **Hosted paid embedding API**
   - Pros: Minimal local memory footprint.
   - Cons: Violates Constitution Principle III (no paid API key required).

## Decision

Lock **`nomic-embed-text` served by Ollama** via `langchain-ollama` as the default embedding backend, matching `AGENTS.md` §3. Do not add `sentence-transformers` to `backend/pyproject.toml`.

## Trade-offs & Consequences

- Backend Docker images remain small and fast to build on an 8 GB RAM laptop.
- Both chat generation (`llama3.2:3b`) and embeddings (`nomic-embed-text`) share `OLLAMA_BASE_URL` and `infra/ollama/pull_models.sh`.
- Unit tests (`008-rag`, `009-agent`, `011-eval`) mock the embedding client so CI stays offline and needs no Ollama runtime.
- `voiceofcustomer-folders-and-deps.md` §3 remains historical reference; if embeddings ever need to run in-process without Ollama, supersede this ADR explicitly via `/speckit-constitution`.
