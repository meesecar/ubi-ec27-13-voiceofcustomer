# Feature Specification: Complaint Data Pipeline & Quality Checks

**Feature Branch**: `003-pipeline`

**Created**: 2026-12-30

**Status**: Approved *(clarifications resolved on 2026-12-30; IDs use `PIPE-01..10` to avoid colliding with assignment IDs `FR-M01..M07`)*

**Input**: User description: "Feature 003-pipeline from AGENTS.md §7: bronze → silver → gold, 5 quality checks; 100k rows, re-run adds 0 duplicates (AC-01)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Single-Command Idempotent Data Loading (Priority: P1)

A developer, data engineer, or reviewer triggers one repeatable action to ingest public US consumer financial complaints (covering three target products: `Credit card`, `Mortgage`, and `Checking or savings account`). Raw records land in a **bronze** staging layer, cleaned and standardized records move to a **silver** layer, summary analytics move to a **gold** layer, and validated complaint records are stored in persistent storage matched by their unique complaint identifier. Triggering the exact same action a second time refreshes existing records without creating duplicate entries or losing previously generated semantic data.

**Why this priority**: Reliable, repeatable loading of 100,000+ complaints with zero duplicates on re-run is the core acceptance criterion `AC-01` and feeds every downstream view, trend report, and drafting workflow.

**Independent Test**: Load the bundled 1,000-row sample dataset into an isolated empty store, record the total complaint count and gold summary totals, execute the exact same load a second time, and confirm zero duplicate records were added and existing semantic annotations remain intact.

**Acceptance Scenarios**:

1. **Given** an empty initialized store and a valid input complaint dataset, **When** the single pipeline action runs once, **Then** raw (bronze), cleaned (silver), and aggregated summary (gold) outputs are produced and all valid allowlisted complaints are persisted.
2. **Given** the same dataset has already been loaded once, **When** the single pipeline action runs a second time, **Then** it finishes cleanly with zero errors, adds **0 duplicate** complaints, and preserves previously saved optional enrichments (such as semantic embeddings) on existing rows.
3. **Given** an input dataset containing complaints for products outside the configured three-product allowlist, **When** cleaning runs, **Then** only complaints belonging to the configured products advance to silver, gold, and persistent storage.

---

### User Story 2 - Observable Data Quality Verification (Priority: P1)

Every time the pipeline runs, at least five automated data quality checks evaluate the cleaned complaint records—checking required fields, identifier uniqueness, allowed product names, valid received dates, and valid timely-response values—and save each check's outcome, measured value, expected threshold, and run identifier into persistent quality history.

**Why this priority**: Automated checks prove the loaded data is trustworthy before managers inspect trend charts or handlers draft customer replies, directly supporting `FR-M01` and `AC-03` reconciliation.

**Independent Test**: Run the quality checks against both a clean dataset (confirming 5+ passing rows saved under one run ID) and intentionally defective datasets containing duplicate IDs, missing required fields, bad dates, and out-of-scope products (confirming failing checks are flagged accurately with clear diagnostics).

**Acceptance Scenarios**:

1. **Given** a cleaned dataset that satisfies all five core rules, **When** quality checks execute, **Then** at least five check records are persisted under the same run identifier, all marked as passed with measured metrics.
2. **Given** a dataset containing a violation (such as missing required identifiers, duplicate identifiers, invalid products, invalid dates, or invalid timely-response flags), **When** quality checks execute, **Then** the affected check is recorded as failed with its measured metric and diagnostic details.
3. **Given** a quality check fails during a pipeline run, **When** the pipeline handles the failure, **Then** it enforces a **strict gate**: records the failing check in `quality_checks`, skips loading complaints into the store, and exits with a clear non-zero error status.

---

### User Story 3 - Repeatable Public Data Fetch & Bundled Sample (Priority: P2)

A reviewer starting from a clean copy of the project can verify the pipeline immediately offline using a committed 1,000-row sample dataset (`pipelines/data/sample/complaints_1k.csv`), and can also run a repeatable fetch step to download 100,000+ complaints across the three products from the public US CFPB complaint source without ever committing bulky raw downloads into version control.

**Why this priority**: Keeps the repository lightweight and secret/raw-data clean (`AC-14`) while still letting any reviewer reproduce the full 100,000+ row volume on demand (`AC-01`, `AC-07`).

**Independent Test**: Confirm the committed 1,000-row sample loads completely offline with zero network calls, verify the fetch step retrieves and stores filtered public data in the ignored raw staging area when tested with simulated responses, and confirm raw/derived data files remain excluded from version control.

**Acceptance Scenarios**:

1. **Given** a clean copy of the project with no internet access, **When** a developer runs the pipeline using the bundled sample dataset, **Then** the full bronze → silver → gold → quality checks → store flow succeeds cleanly.
2. **Given** internet access and the default date window **from `2023-01-01` onward** (overridable via configuration), **When** the fetch step runs, **Then** it downloads complaints for the three target products into the ignored bronze staging location.
3. **Given** a reviewer checks tracked project files after running the pipeline, **When** they inspect version control status, **Then** zero raw downloads and zero derived intermediate/summary data files are tracked—only the bundled 1,000-row sample and the fetch script.

---

### Edge Cases

- What happens when the raw input contains duplicate complaint IDs within the same batch? Duplicates are resolved deterministically (retaining one canonical record, preferring the latest/last occurrence) before writing cleaned outputs or loading persistent storage.
- What happens when optional fields (such as consumer narrative, sub-product, sub-issue, company response, ZIP code, state, or timely response) are blank or missing? Blank optional fields are normalized cleanly to empty/absent values without failing the row.
- What happens when a row is missing mandatory fields (complaint ID, received date, product, or issue) or has an unparseable received date? The invalid row is excluded during cleaning and counted in run diagnostics rather than crashing the entire run.
- What happens when the `state` field contains a full US territory name (such as `"UNITED STATES MINOR OUTLYING ISLANDS"`)? It is preserved intact without truncation or rejection.
- What happens when the pipeline runs against a persistent store whose structure has not been initialized yet? It stops with a clear, actionable message instructing the operator to initialize the schema first.
- What happens when a complaint already exists in the store with an optional semantic representation (embedding) and the pipeline re-runs? Refreshing the complaint's core metadata must never wipe out its existing semantic representation.
- What happens when a complaint in the store already has attached response plans? Re-running or filtering never deletes existing complaint rows that hold response plans.
- What happens when the real CFPB sample is fetched? Rows contain only public CFPB fields (already redacted by CFPB for consumer privacy) filtered to the three target products.

## Requirements *(mandatory)*

### Functional Requirements

- **PIPE-01**: The system MUST provide a single repeatable command that executes the complete end-to-end flow: input acquisition → raw staging (bronze) → cleaning and standardization (silver) → summary aggregation (gold) → quality checks → persistent storage load. *(Maps to `AC-01`)*
- **PIPE-02**: The system MUST include both a repeatable fetch step for downloading 100,000+ public US CFPB complaints (defaulting to **from `2023-01-01` onward**, configurable) for the three products (`Credit card`, `Mortgage`, `Checking or savings account`) and a committed 1,000-row sample dataset (`pipelines/data/sample/complaints_1k.csv`) containing **real public US CFPB rows** filtered to those three products. *(Supports `AC-01`, `AC-14`)*
- **PIPE-03**: The bronze-to-silver cleaning step MUST standardize column names, restrict records to the configured product allowlist, parse received dates and timely-response indicators into proper typed values, trim surrounding whitespace, normalize blank optional fields to absent values, preserve full territory names in `state`, and deduplicate on complaint identifier.
- **PIPE-04**: The silver-to-gold aggregation step MUST produce reproducible summary datasets for monthly complaint trends (grouped by month, product, issue, and state) and a theme-summary structure ready for downstream reconciliation in `004-themes` and `006-read-api`. *(Supports `AC-03`)*
- **PIPE-05**: Every pipeline run MUST execute at least five automated data quality checks—covering required-field completeness, complaint ID uniqueness, product allowlist conformance, valid received-date formatting/range, and timely-response value validity—and persist each outcome (run ID, check name, pass/fail flag, measured value, expected threshold, details, and timestamp) into `quality_checks`. If **any** check fails, the pipeline MUST enforce a **strict gate**: persist the check results, skip loading complaints into `complaints`, and exit non-zero.
- **PIPE-06**: Loading cleaned complaints into persistent storage MUST match existing records by complaint identifier so re-runs update mutable complaint fields and add **0 duplicate** records, while preserving existing creation timestamps and existing optional semantic representations (embeddings). *(Maps to `AC-01`)*
- **PIPE-07**: Raw downloaded datasets and all derived bronze, silver, and gold output files MUST remain excluded from version control; only the 1,000-row sample dataset and fetch logic may be committed. *(Supports `AC-14`)*
- **PIPE-08**: The pipeline MUST respect an explicit product list and date range configuration rather than hard-coding machine-specific paths or embedded credentials. *(Supports `AC-14`)*
- **PIPE-09**: On failure before loading (missing input file, malformed required columns, or uninitialized persistent store), the pipeline MUST exit cleanly with a clear, non-sensitive error message identifying the problem and next step.
- **PIPE-10**: All automated pipeline tests (cleaning rules, aggregation totals, quality checks, simulated public fetch, and idempotent database loading against an isolated test store) MUST run completely offline without external internet access, paid keys, or local large-model runtimes.

### Key Entities

- **Raw Complaint Batch (Bronze)**: Unmodified complaint records obtained from the public CFPB source or bundled sample dataset, stored locally for traceability before cleaning.
- **Cleaned Complaint Set (Silver)**: Standardized, typed, allowlist-filtered, deduplicated complaint records representing the single clean source passed to aggregation, quality checks, and persistent storage.
- **Summary Aggregates (Gold)**: Precomputed monthly issue trend counts (by month, product, issue, and state) and a theme-summary structure ready to reconcile with downstream dashboard/API queries.
- **Quality Check Result**: One recorded validation check outcome tied to a single pipeline run identifier, including check name, pass/fail outcome, measured metric, expected threshold, diagnostic details, and execution timestamp.
- **Persisted Complaint Record**: A complaint record stored in `complaints` and keyed by its unique CFPB complaint identifier, safely refreshed on re-run without duplicating rows or overwriting existing semantic representations.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A single pipeline command processes the bundled 1,000-row sample end-to-end (bronze → silver → gold → quality checks → persistent store) with **0 errors** in under **60 seconds** on a standard 8 GB memory laptop.
- **SC-002**: Executing the pipeline **2 consecutive times** on the same dataset adds **0 duplicate** records in persistent storage and preserves **100%** of previously stored semantic representations on refreshed rows. *(`AC-01`)*
- **SC-003**: **100%** of executed runs persist at least **5 distinct quality check results** under a shared run identifier, accurately flagging injected violations in tests.
- **SC-004**: Gold monthly trend totals equal the exact count of valid cleaned silver complaints (**0 reconciliation discrepancy**). *(`AC-03`)*
- **SC-005**: The fetch workflow supports retrieving **100,000+ complaint rows** across the three configured products without exceeding laptop memory limits (8 GB RAM target). *(`AC-01`)*
- **SC-006**: **0** raw downloads or derived bronze/silver/gold output files are tracked in version control. *(`AC-14`)*
- **SC-007**: **100%** of automated pipeline tests pass offline with **0 external network** or model-runtime dependencies.

## Assumptions

- **Schema dependency**: `002-schema` is already merged into `main`, providing the `complaints` and `quality_checks` tables (including `complaints.state` at 64 characters and nullable `complaints.embedding`).
- **Scope boundary**: Theme assignment (`004-themes`), authentication (`005-auth`), trend/explorer APIs (`006-read-api`), and user interface charts (`007-frontend-core`) are intentionally out of scope for `003-pipeline`.
- **Implementation neutrality**: Specific processing libraries, file formats, CLI frameworks, and SQL upsert statements are omitted here; they will be documented in **ADR-003** and `/speckit-plan`.
- **Public dataset privacy**: US CFPB consumer complaints are public government records with consumer personally identifiable information already redacted by the CFPB before publication.
- **Test database isolation**: Database integration tests will require an explicit isolated test database ending in `_test` (no fallback to the main application database), matching the safety rule established in `002-schema`.
