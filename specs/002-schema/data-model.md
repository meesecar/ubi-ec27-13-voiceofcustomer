# Data Model: Core Data Schema (`002-schema`)

**Feature**: `002-schema` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md) | **ADRs**: [ADR-001](../../docs/adr/001-embedding-backend.md), [ADR-002](../../docs/adr/002-pgvector-not-separate-store.md)

PostgreSQL 16 + `pgvector` schema containing **exactly the 9 mandated domain tables**. All constraints use deterministic names via `MetaData(naming_convention=...)` in `backend/app/models/base.py`.

## Entity Relationship Diagram

```mermaid
erDiagram
    complaints ||--o{ complaint_themes : "tagged_with"
    themes ||--o{ complaint_themes : "classifies"
    complaints ||--o{ response_plans : "has_plans"
    complaints ||--o{ agent_runs : "analyzed_by"
    users ||--o{ agent_runs : "triggered_by (opt)"
    agent_runs ||--o{ response_plans : "produced (opt)"
    users ||--o{ response_plans : "reviewed_by (opt)"
    users ||--o{ audit_log : "acted_by (opt)"
```

*(Note: `quality_checks` and `doc_chunks` are standalone operational/RAG tables with no required foreign keys to the complaint tables.)*

---

## Tables (9 Mandated)

### 1. `complaints`
Natural external primary key matching CFPB Complaint ID (`AC-01` idempotent upserts).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `complaint_id` | `VARCHAR(64)` | NO | — | `PK` (`pk_complaints`) |
| `date_received` | `DATE` | NO | — | Indexed for trend/date filters |
| `product` | `VARCHAR(128)` | NO | — | Indexed |
| `sub_product` | `VARCHAR(128)` | YES | `NULL` | Optional metadata |
| `issue` | `VARCHAR(255)` | NO | — | Indexed |
| `sub_issue` | `VARCHAR(255)` | YES | `NULL` | Optional metadata |
| `narrative` | `TEXT` | YES | `NULL` | Optional consumer complaint narrative |
| `embedding` | `VECTOR(768)` | YES | `NULL` | **Optional** (`Q2 → C`, `nomic-embed-text`) |
| `company` | `VARCHAR(255)` | YES | `NULL` | |
| `state` | `VARCHAR(16)` | YES | `NULL` | Indexed (e.g., `CA`, `NY`) |
| `zip_code` | `VARCHAR(16)` | YES | `NULL` | Optional |
| `submitted_via` | `VARCHAR(64)` | YES | `NULL` | Channel (Web, Phone, etc.) |
| `company_response` | `VARCHAR(128)` | YES | `NULL` | |
| `timely_response` | `BOOLEAN` | YES | `NULL` | |
| `ingested_at` | `TIMESTAMPTZ` | NO | `now()` | Server default |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | Server default; updated on upsert |

**Indexes**:
- `ix_complaints_product_date` on `(product, date_received)`
- `ix_complaints_issue` on `(issue)`
- `ix_complaints_state` on `(state)`
- `ix_complaints_date_received` on `(date_received)`
- `ix_complaints_embedding_hnsw` partial HNSW (`vector_cosine_ops`) on `(embedding)` `WHERE embedding IS NOT NULL`

---

### 2. `themes`
Business problem categories (e.g., "unexpected fee", "billing dispute"). Starter catalog owned by `004-themes` (`Q3 → B`).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `name` | `VARCHAR(128)` | NO | — | `UNIQUE` (`uq_themes_name`) |
| `description` | `TEXT` | YES | `NULL` | Plain-language meaning |
| `keywords` | `JSONB` | NO | `'[]'::jsonb` | Keyword list/criteria for rule tagger |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |

---

### 3. `complaint_themes`
Many-to-many join between `complaints` and `themes` with tagging metadata.

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `complaint_id` | `VARCHAR(64)` | NO | — | `PK` (part 1), `FK -> complaints.complaint_id ON DELETE CASCADE` |
| `theme_id` | `BIGINT` | NO | — | `PK` (part 2), `FK -> themes.id ON DELETE CASCADE` |
| `method` | `VARCHAR(32)` | NO | — | `CHECK (method IN ('keyword', 'llm', 'manual'))` |
| `confidence` | `DOUBLE PRECISION` | NO | — | `CHECK (confidence >= 0.0 AND confidence <= 1.0)` |
| `tagged_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Indexes**:
- Composite `PK` covers lookup by `complaint_id` (and enforces uniqueness per complaint-theme pair).
- `ix_complaint_themes_theme_id` on `(theme_id)` (fast reverse traversal from theme to complaints).

---

### 4. `users`
Operator accounts for authentication (`005-auth`) and role enforcement (`handler` / `approver`).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `email` | `VARCHAR(255)` | NO | — | Normalized lowercase in app; unique via `uq_users_email_lower` |
| `full_name` | `VARCHAR(255)` | NO | — | Display name |
| `password_hash` | `VARCHAR(255)` | NO | — | Non-plaintext bcrypt hash only |
| `role` | `VARCHAR(32)` | NO | — | `CHECK (role IN ('handler', 'approver'))` |
| `is_active` | `BOOLEAN` | NO | `true` | Prefer disabling over deleting |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Indexes**:
- `uq_users_email_lower` **UNIQUE** functional index on `(lower(email))`

---

### 5. `agent_runs`
Execution trace for the bounded drafting assistant (`AC-13`, max 8 steps / 60s timeout). Exists independently so failed/timed-out runs are recorded even if no `response_plan` is saved.

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `complaint_id` | `VARCHAR(64)` | NO | — | `FK -> complaints.complaint_id ON DELETE CASCADE` |
| `triggered_by` | `BIGINT` | YES | `NULL` | `FK -> users.id ON DELETE SET NULL` |
| `status` | `VARCHAR(32)` | NO | — | `CHECK (status IN ('running', 'completed', 'failed', 'timeout', 'step_limit'))` |
| `step_count` | `INTEGER` | NO | `0` | `CHECK (step_count >= 0 AND step_count <= 8)` |
| `duration_ms` | `INTEGER` | YES | `NULL` | `CHECK (duration_ms IS NULL OR duration_ms >= 0)` |
| `tool_trace` | `JSONB` | NO | `'[]'::jsonb` | Ordered list of `{step, tool, args_summary, result_summary, duration_ms}` |
| `error_summary` | `TEXT` | YES | `NULL` | Safe non-secret failure description |
| `started_at` | `TIMESTAMPTZ` | NO | `now()` | |
| `completed_at` | `TIMESTAMPTZ` | YES | `NULL` | |

**Indexes**:
- `ix_agent_runs_complaint_id_started_at` on `(complaint_id, started_at)`

---

### 6. `response_plans`
Drafted response plans requiring human review before sending (`AC-04`, `AC-05`, `AC-13`).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `complaint_id` | `VARCHAR(64)` | NO | — | `FK -> complaints.complaint_id ON DELETE CASCADE` |
| `agent_run_id` | `BIGINT` | YES | `NULL` | `FK -> agent_runs.id ON DELETE SET NULL` |
| `created_by` | `BIGINT` | YES | `NULL` | `FK -> users.id ON DELETE SET NULL` |
| `reviewed_by` | `BIGINT` | YES | `NULL` | `FK -> users.id ON DELETE SET NULL` (approver) |
| `plan_summary` | `TEXT` | NO | — | Short action plan summary |
| `draft_reply` | `TEXT` | NO | — | Customer-facing drafted response |
| `citations` | `JSONB` | NO | `'[]'::jsonb` | Source references (`doc_source`, `section`, `chunk_id`) |
| `status` | `VARCHAR(32)` | NO | `'draft'` | `CHECK (status IN ('draft', 'ready_to_send', 'rejected'))` (`Q1 → B`) |
| `decided_at` | `TIMESTAMPTZ` | YES | `NULL` | Required when `status` is `ready_to_send` or `rejected` |
| `review_note` | `TEXT` | YES | `NULL` | Optional approval/rejection note |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Table Check Constraints**:
- `ck_response_plans_status`: `status IN ('draft', 'ready_to_send', 'rejected')`
- `ck_response_plans_decision_consistency`: `(status = 'draft' AND decided_at IS NULL) OR (status IN ('ready_to_send', 'rejected') AND decided_at IS NOT NULL)`

**Indexes**:
- `ix_response_plans_status_created_at` on `(status, created_at)` (approval queue)
- `ix_response_plans_complaint_id` on `(complaint_id)`

---

### 7. `audit_log`
Append-only immutable history of sensitive state changes (`SCHM-06`, `AC-05`). Protected by trigger `trg_audit_log_append_only` (`BEFORE UPDATE OR DELETE`).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `actor_id` | `BIGINT` | YES | `NULL` | `FK -> users.id ON DELETE SET NULL` (NULL for system/seed events) |
| `action` | `VARCHAR(64)` | NO | — | e.g., `plan_created`, `plan_approved`, `plan_rejected` |
| `entity_type` | `VARCHAR(64)` | NO | — | e.g., `response_plan`, `user` |
| `entity_id` | `VARCHAR(128)` | NO | — | String ID of target record |
| `previous_state` | `JSONB` | YES | `NULL` | Snapshot before change |
| `new_state` | `JSONB` | YES | `NULL` | Snapshot after change |
| `reason` | `TEXT` | YES | `NULL` | Optional note/reason |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Indexes**:
- `ix_audit_log_created_at` on `(created_at)` (chronological audit view)
- `ix_audit_log_entity` on `(entity_type, entity_id)` (history for one record)

**Trigger**:
- `prevent_audit_log_mutation()` + `trg_audit_log_append_only`: raises `EXCEPTION 'audit_log is append-only'` on any `UPDATE` or `DELETE`. (Both dropped in `downgrade()`.)

---

### 8. `quality_checks`
Pipeline validation results recorded per run (`003-pipeline`).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `run_id` | `VARCHAR(64)` | NO | — | Pipeline run identifier |
| `check_name` | `VARCHAR(128)` | NO | — | e.g., `non_null_complaint_id`, `product_allowlist` |
| `passed` | `BOOLEAN` | NO | — | Pass/fail flag |
| `metric_value` | `DOUBLE PRECISION` | YES | `NULL` | Measured numeric value (e.g., null rate, row count) |
| `threshold` | `VARCHAR(128)` | YES | `NULL` | Expected threshold description |
| `details` | `JSONB` | NO | `'{}'::jsonb` | Extra non-sensitive diagnostics |
| `executed_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Indexes**:
- `ix_quality_checks_run_id` on `(run_id)`
- `ix_quality_checks_executed_at` on `(executed_at)`

---

### 9. `doc_chunks`
Chunked guideline, tone-guide, and resolved-sample passages with required `pgvector` embeddings (`008-rag`, `ADR-001`, `ADR-002`).

| Column | Type | Null | Default | Constraints / Notes |
|--------|------|------|---------|---------------------|
| `id` | `BIGINT` | NO | IDENTITY | `PK` |
| `doc_source` | `VARCHAR(255)` | NO | — | e.g., `complaint_handling_guidelines.md` |
| `section` | `VARCHAR(255)` | YES | `NULL` | Section heading for citations |
| `chunk_index` | `INTEGER` | NO | — | `CHECK (chunk_index >= 0)` |
| `content` | `TEXT` | NO | — | Chunk passage text |
| `chunk_metadata` | `JSONB` | NO | `'{}'::jsonb` | Optional metadata (`doc_type`, `tags`, etc.) *(avoids SQLAlchemy reserved name `metadata`)* |
| `embedding` | `VECTOR(768)` | NO | — | **Required** (`nomic-embed-text`, `Q2 → C`) |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |

**Constraints & Indexes**:
- `uq_doc_chunks_doc_source_chunk_index` (`UNIQUE (doc_source, chunk_index)`) — makes RAG re-ingestion idempotent.
- `ix_doc_chunks_doc_source` on `(doc_source)`
- `ix_doc_chunks_embedding_hnsw` HNSW (`vector_cosine_ops`) on `(embedding)`

---

## State Transitions (`response_plans.status`)

```text
  [Agent save_plan]
          │
          ▼
       (draft)  ──── approver approve (sets decided_at, reviewed_by, audit_log) ───► (ready_to_send)
          │
          └──────── approver reject  (sets decided_at, reviewed_by, review_note, audit_log) ───► (rejected)
```

- Agent (`009-agent`) **may only insert `draft`**.
- Only backend approver endpoints (`010-approval`) transition `draft` → `ready_to_send` or `draft` → `rejected`.
- `ready_to_send` and `rejected` require `decided_at IS NOT NULL` at the database level.
