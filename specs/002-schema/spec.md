# Feature Specification: Core Data Schema & Seed Baseline

**Feature Branch**: `002-schema`

**Created**: 2026-12-30

**Status**: Approved *(clarifications resolved on 2026-12-30; IDs use `SCHM-01..12` to avoid colliding with assignment IDs `FR-M01..M07`)*

**Input**: User description: "002-schema" (Feature row 2 in `AGENTS.md` §7: "tables, constraints, indexes, seed users — Alembic creates all tables from empty DB", constrained by `.specify/memory/constitution.md` and `docs/context/` reference docs).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reproducible Schema Setup from Empty Storage (Priority: P1)

A developer or reviewer starts with a completely empty persistent store and runs the schema initialization step once. All nine mandated domain collections—customer complaints, theme definitions, complaint-to-theme links, response plans, user accounts, audit history entries, data quality check records, assistant execution traces, and knowledge document chunks—are created in a single consistent step with all uniqueness, completeness, and relationship rules active. Running the initialization step again produces no errors and leaves the structure unchanged.

**Why this priority**: Every downstream feature (data loading, theme tagging, sign-in, trend views, conversational guidance, drafting, and approval) depends on a single, trustworthy, repeatable structure created from scratch.

**Independent Test**: Start against an empty store, execute the schema initialization step, verify all nine domain collections and their rules exist, then execute it a second time and verify zero errors and zero duplicate structures.

**Acceptance Scenarios**:

1. **Given** an empty persistent store with no application tables, **When** schema initialization runs once, **Then** all nine mandated domain collections (`complaints`, `themes`, `complaint_themes`, `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`, `doc_chunks`) are created with their required relationships and integrity rules.
2. **Given** the schema is already initialized at the latest version, **When** schema initialization runs again, **Then** it succeeds cleanly as a no-op with zero errors and no data loss.
3. **Given** the schema is rolled back by one revision during testing and re-applied, **When** initialization runs again, **Then** the store cleanly returns to the full target structure.

---

### User Story 2 - Enforced Data Integrity & Safe Defaults (Priority: P1)

The data pipeline, application services, and automated tests write records into the store while attempting both valid and invalid operations. Duplicate complaints, orphan links, unknown user roles, invalid response-plan states, missing required fields, and invalid confidence scores are automatically rejected by the store itself—even if an upstream script has a bug.

**Why this priority**: Structural guardrails prevent silent corruption such as duplicate complaints (`AC-01`), unauthorized approval states (`AC-05`), or untraceable audit records from ever entering the system.

**Independent Test**: Attempt to insert duplicate complaint identifiers, duplicate theme links, invalid user roles, invalid response-plan statuses, orphan references, and out-of-range scores, and confirm every invalid write is rejected while valid records succeed.

**Acceptance Scenarios**:

1. **Given** a complaint record already exists with identifier `C-1001`, **When** a second record with identifier `C-1001` is inserted, **Then** the store rejects the duplicate rather than saving two copies.
2. **Given** a response plan is created without an explicit status, **When** it is saved, **Then** its status defaults strictly to `draft` rather than any approved or send-ready state.
3. **Given** a record references a nonexistent complaint, theme, user, or response plan, **When** it is saved, **Then** the store rejects the orphan reference.
4. **Given** a user account is saved with an unsupported role or a response plan is saved with an unsupported status, **When** the write is attempted, **Then** the store rejects the invalid value.
5. **Given** a theme assignment records a confidence value outside the valid range (0 to 1 inclusive) or a quality check records an invalid pass/fail outcome, **When** the write is attempted, **Then** the store rejects it.

---

### User Story 3 - Repeatable Baseline Seed Accounts (Priority: P2)

A reviewer or developer preparing a fresh local environment runs the repeatable seeding action so demo accounts exist for both required roles: a complaint handler (`handler`) and a team lead approver (`approver`). Credentials are never hard-coded as real secrets in source control, passwords are stored only in protected non-plaintext form, and re-running the seeding action creates zero duplicate accounts.

**Why this priority**: Without repeatable demo accounts for both roles, reviewers cannot test sign-in (`005-auth`), workspace drafting (`009-agent`), or approval enforcement (`010-approval`) from a clean setup.

**Independent Test**: Run the seeding action on a freshly initialized store, verify both role accounts exist with non-plaintext stored credentials, then re-run it and confirm the account count remains unchanged.

**Acceptance Scenarios**:

1. **Given** a freshly initialized store with no users, **When** the seeding action runs once, **Then** demo accounts exist for both the `handler` and `approver` roles with distinct usernames/emails and protected (non-plaintext) stored credentials.
2. **Given** the baseline seed accounts already exist, **When** the seeding action runs again, **Then** it finishes without error and creates zero duplicate accounts.
3. **Given** a reviewer inspects the repository files and logs produced by seeding, **When** they check for passwords, **Then** no real secrets are committed and no passwords are printed in logs or output.

---

### User Story 4 - Fast Lookups for Exploration, Trends & Similarity (Priority: P2)

Analysts, handlers, and automated checks filter complaints by product, issue, state, and received date; aggregate monthly trends; inspect pending response plans by status; trace agent runs for a complaint; read audit history chronologically; and retrieve relevant knowledge chunks efficiently once the dataset reaches 100,000+ complaints.

**Why this priority**: Designing lookup paths alongside the schema ensures the explorer, dashboard, approval queue, and retrieval workflows stay responsive as volume grows to the target 100,000+ complaints.

**Independent Test**: Verify the schema defines dedicated fast-lookup paths on the primary filtering, sorting, relationship, and chronological audit attributes, and confirm representative queries succeed cleanly.

**Acceptance Scenarios**:

1. **Given** the schema is initialized, **When** its structure is inspected, **Then** fast-lookup paths exist for complaint filtering (product, issue, state, date received), response-plan status queries, audit history ordering, agent run lookups by complaint, and theme-to-complaint traversal.
2. **Given** knowledge document chunks are stored with semantic representations, **When** similarity lookup is performed, **Then** the store supports retrieving nearest relevant chunks from the same persistent store.

---

### Edge Cases

- What happens when a complaint has no customer narrative (empty or absent text) or missing optional metadata (such as sub-issue, company response, or ZIP code)? Those optional fields are accepted as empty/absent while required identification and core classification fields remain mandatory.
- What happens when the same complaint matches multiple themes at the same time? Multiple distinct complaint-to-theme links are allowed, while linking the exact same complaint to the exact same theme twice is rejected.
- What happens when a complaint receives a newly drafted response plan after an earlier draft already exists? Multiple response plan versions or attempts for a single complaint are allowed so prior drafts and audit trails remain traceable.
- What happens when someone attempts to modify or remove a historical `audit_log` entry? Audit entries are designed to be append-only historical records referencing the actor, action, target entity, timestamp, and state transition details.
- What happens when the seeding action runs before schema initialization? Seeding fails clearly with an actionable message indicating the schema has not been initialized yet, rather than silently creating partial state.
- What happens when two different users try to register or seed with the same email/username (differing only in letter casing)? Uniqueness prevents duplicate accounts for the same identifier.
- What happens when an agent run fails, times out, or hits its step limit before saving a plan? `agent_runs` can record the run outcome, step count, duration, tool trace, and optional error summary even when no `response_plan` was created.

## Requirements *(mandatory)*

### Functional Requirements

- **SCHM-01**: The system MUST initialize all nine mandated domain collections from an empty persistent store in a single repeatable, versioned step: `complaints`, `themes`, `complaint_themes`, `response_plans`, `users`, `audit_log`, `quality_checks`, `agent_runs`, and `doc_chunks`.
- **SCHM-02**: The schema MUST enforce unique natural identification on `complaints` (unique `complaint_id`), unique naming on `themes`, unique composite pairing on `complaint_themes` (one link per complaint-theme pair), and unique account identifiers on `users` so re-runs cannot create duplicates. *(Supports `AC-01`)*
- **SCHM-03**: The schema MUST enforce referential integrity linking `complaint_themes` to `complaints` and `themes`, `response_plans` to `complaints` (and optionally to the approving `user` and originating `agent_run`), `agent_runs` to `complaints` (and optionally initiating `user`), and `audit_log` to the acting `user` (when user-initiated).
- **SCHM-04**: The schema MUST restrict `users` roles strictly to `handler` and `approver`, and MUST restrict `response_plans` statuses strictly to `draft`, `ready_to_send`, and `rejected`, defaulting every newly created response plan to `draft` (the automated assistant writes `draft` only; only approvers transition a plan to `ready_to_send` or `rejected`). *(Supports `AC-05`, `AC-11`, `AC-13`)*
- **SCHM-05**: The schema MUST record on `response_plans` the drafted reply content, cited guideline/source references, current status, creator/reviewer references, decision timestamp (recorded when transitioned to `ready_to_send` or `rejected`), optional review/rejection note, and creation/update timestamps. *(Supports `AC-04`, `AC-05`, `AC-13`)*
- **SCHM-06**: The schema MUST record on `audit_log` append-only traceability entries capturing who acted, what action occurred, target entity type and identifier, previous and new states (where applicable), optional note/reason, and timestamp. *(Supports `AC-05`)*
- **SCHM-07**: The schema MUST record on `quality_checks` each pipeline check execution, including run identifier, check name, pass/fail status, measured metric value, expected threshold/details, and execution timestamp.
- **SCHM-08**: The schema MUST record on `agent_runs` each assistant drafting run, including complaint reference, step count, completion status (e.g., completed, failed, timed out, step limit reached), ordered tool-call trace, duration, optional error summary, and timestamps. *(Supports `AC-13`)*
- **SCHM-09**: The schema MUST store semantic representations on `doc_chunks` alongside document source name, section heading, chunk text, chunk index, and metadata, and MUST provide an optional (nullable) semantic representation field on `complaints` so a subset of complaints can be embedded later without requiring embeddings for all 100,000+ rows. *(Supports `AC-04`, `AC-06`)*
- **SCHM-10**: The schema MUST define fast-lookup paths for primary access patterns: complaint filtering by product, issue, state, and date received; complaint-theme traversal; response-plan filtering by status and complaint; chronological audit history; agent runs by complaint; and similarity lookup on semantic representations.
- **SCHM-11**: The system MUST provide a repeatable seeding action that seeds only the two baseline demo user accounts (`handler` and `approver`) with non-plaintext stored passwords driven by configuration defaults/placeholders (never committed real secrets). *(Supports `AC-11`, `AC-14`)*
- **SCHM-12**: Automated verification for schema creation, constraints, defaults, idempotent seeding, and rollback/re-apply MUST run locally against an isolated test store without requiring external internet services, paid keys, or local large-model runtimes.

### Key Entities

- **`complaints`**: One public consumer financial complaint record containing a unique external complaint identifier, date received, product, sub-product, issue, sub-issue, optional consumer narrative, optional semantic representation (nullable, for selective similarity search), company name, state, optional ZIP code, submission channel, company response, timely response flag, and ingestion timestamps.
- **`themes`**: A named business problem category (for example, unexpected fee or billing dispute) with a unique name, optional plain-language description, and matching criteria/keywords metadata.
- **`complaint_themes`**: Association linking a complaint to one or more themes, recording the tagging method (rule-based or model-assisted), confidence score (0 to 1), and timestamp.
- **`response_plans`**: A drafted customer reply plan tied to a complaint, storing the plan summary, drafted response text, cited source references, status (`draft`, `ready_to_send`, or `rejected`; default `draft`), optional originating agent run, optional reviewing/approving user, decision timestamp, optional review note, and created/updated timestamps.
- **`users`**: An authenticated operator account with unique username/email, display name, protected password hash, role (`handler` or `approver`), active flag, and timestamps.
- **`audit_log`**: An immutable chronological record of sensitive state changes (especially response plan creation, approval, and rejection events), recording actor, action, target entity type/id, before/after state snapshots, optional reason, and timestamp.
- **`quality_checks`**: One outcome row from a data pipeline validation check, capturing pipeline run identifier, check name, pass/fail status, measured metric, threshold/details, and timestamp.
- **`agent_runs`**: One execution trace of the automated drafting assistant for a complaint, capturing complaint reference, optional triggering user, status, step count (bounded), total duration, ordered tool-call trace, optional error summary, and timestamps.
- **`doc_chunks`**: One searchable passage split from internal guideline, tone guide, or resolved-sample documents, storing source document name, section heading, chunk order, passage text, metadata, and semantic representation for similarity lookup.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Initializing from a completely empty store creates **9 out of 9** mandated domain collections with **0 errors** in a single command.
- **SC-002**: Re-running both schema initialization and baseline seeding **2 consecutive times** produces **0 errors** and **0 duplicate** structures, user accounts, or seeded records.
- **SC-003**: **100%** of tested integrity violations (duplicate complaint ID, duplicate complaint-theme pair, invalid role, invalid status, orphan foreign key, out-of-range confidence score) are rejected by the store itself.
- **SC-004**: Rolling back the schema revision and re-applying it returns the store to the exact target structure with **0 leftover artifacts** or errors.
- **SC-005**: **0** plaintext passwords or real credentials appear in any committed file, seed configuration, or stored user record. *(`AC-14`)*
- **SC-006**: All schema and constraint verification tests complete offline with **0 external network** or model-runtime dependencies, maintaining overall backend test line coverage at **≥ 60%**.

## Assumptions

- **Implementation neutrality**: Specific migration tools, ORM libraries, vector storage extensions, password hashing algorithms, and SQL column types are intentionally omitted here; they are governed by `.specify/memory/constitution.md` and will be detailed in `/speckit-plan`.
- **Embedding dimensions**: Semantic representation size matches the project's locked local embedding model decision recorded in `docs/adr/001-embedding-backend.md` (exact dimension documented in `/speckit-plan`).
- **Audit immutability**: `audit_log` rows are treated as append-only historical records; normal application flows never edit or delete existing audit rows.
- **Downstream feature boundaries**: Populating `complaints` from CFPB data belongs to `003-pipeline`, creating the starter `themes` catalog and tagging rules/evaluation belong to `004-themes`, login endpoints and token handling belong to `005-auth`, read APIs belong to `006-read-api`, guideline chunk ingestion belongs to `008-rag`, agent drafting belongs to `009-agent`, and approval/rejection endpoints and UI belong to `010-approval`.
- **Scope**: Supporting 100,000+ complaint rows cleanly on a standard 8 GB memory laptop is the target scale for lookup path design.
- **Password storage & demo defaults**: Demo seed credentials will be read from environment variables with clearly labeled placeholder/local-only defaults in `.env.example` (never real secrets), and stored only as non-plaintext hashes.
