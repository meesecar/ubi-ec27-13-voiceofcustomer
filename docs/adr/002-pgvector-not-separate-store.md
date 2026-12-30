# ADR-002: Store Embeddings with `pgvector` Inside PostgreSQL Instead of a Separate Vector Database

- **Status**: Accepted
- **Date**: 2026-12-30
- **Feature**: `002-schema` (also supports `008-rag` and `009-agent`)

## Context

VoiceOfCustomer needs semantic similarity search in two places:
- Retrieving relevant guideline, tone-guide, and resolved-sample passages from `doc_chunks` (`008-rag`).
- Optionally finding similar historical complaints from `complaints` (`002-schema` decision Q2 → C: required embedding column on `doc_chunks`, nullable optional embedding column on `complaints` so a subset can be embedded without embedding all 100,000+ rows).

The project must run locally with `docker compose up` on an 8 GB RAM laptop (`AC-07`), require no paid API keys or cloud services, and keep schema migrations and backups simple enough to explain in a 15-minute demo.

## Options Considered

1. **`pgvector` extension inside our existing PostgreSQL 16 container (`pgvector/pgvector:pg16`)**
   - Pros: Zero extra containers or memory overhead; already enabled in `infra/postgres/init.sql`; single Alembic migration history and backup; native SQL joins combine metadata filters (product, issue, state, document source) and vector similarity in one query; no cross-store sync bugs.
   - Cons: Less specialized horizontal scaling than dedicated vector engines when indexing tens of millions of vectors.
2. **Separate vector database (e.g., Chroma, Qdrant, Milvus, Weaviate) alongside PostgreSQL**
   - Pros: Purpose-built vector indexing, built-in collection management, and independent scaling for very large corpora.
   - Cons: Adds another service to Docker Compose, increases RAM usage on an 8 GB laptop, requires keeping two stores synchronized (risking stale or orphan vectors), and splits backup/migration/testing across two databases.
3. **In-memory NumPy/FAISS index saved to disk**
   - Pros: Fast for tiny read-only corpora with no extra server process.
   - Cons: No transactional updates or SQL metadata filtering, fragile persistence across container restarts, and poor fit for multi-user writes or relational integrity.

## Decision

Use **`pgvector` inside PostgreSQL 16** (`pgvector/pgvector:pg16`) to store embeddings directly on `doc_chunks` (non-null once ingested) and optionally on `complaints` (nullable). Do not add a separate vector database service.

Embedding dimensionality matches our locked local embedding model (`nomic-embed-text`, per [ADR-001](./001-embedding-backend.md)), with exact index choices (such as HNSW vs. IVFFlat vs. exact scan for small tables) finalized during `/speckit-plan`.

## Trade-offs & Consequences

- **Operational simplicity**: The whole stack stays on one database container (`postgres`), keeping RAM usage low and `docker compose up` reliable (`AC-07`).
- **Strong consistency**: Relational metadata and embedding vectors live in the same transaction; deleting or updating a row never leaves a dangling vector in another store.
- **Scale ceiling**: At tens of millions of embeddings or heavy concurrent vector search load, a dedicated vector store would outperform `pgvector`—well outside this project's scope (~100k complaints, small guideline corpus). If future requirements exceed single-node Postgres capacity, supersede this ADR explicitly.
- **Testing**: Offline unit tests for `002-schema` run against a local/test PostgreSQL instance with `pgvector` enabled and need no external services or Ollama runtime.
