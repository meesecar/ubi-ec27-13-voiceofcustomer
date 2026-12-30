# Technical Research: Complaint Data Pipeline (`003-pipeline`)

**Feature**: `003-pipeline` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md) | **ADR**: [ADR-003](../../docs/adr/003-pandas-pipeline-not-spark.md)

---

## 1. Public CFPB Data Acquisition (`Q1 → A`, `Q3 → A`)

- **Primary endpoint**: US CFPB Consumer Complaint Database Search API:
  `https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/`
  - Supports `format=csv`, `product=...` (repeatable), `date_received_min=YYYY-MM-DD` (default `2023-01-01`), `date_received_max=YYYY-MM-DD` (optional), `size=...`, and `has_narrative=true` (optional — do NOT force `has_narrative=true` on full loads so empty narratives stay represented!).
  - Send an explicit `User-Agent` header and retry transient `429`/`5xx` responses with simple backoff.
  - Stream response directly to disk (`pipelines/data/bronze/cfpb_complaints.csv`) via `requests.get(..., stream=True, timeout=60)` so memory stays tiny even for 100k+ rows.
- **Note on bulk CSV zip**: For full multi-million-row snapshots, CFPB also offers `https://files.consumerfinance.gov/ccdb/complaints.csv.zip`, which can be read straight into `bronze` and filtered in chunks — `fetch_cfpb.py` uses the Search API with `format=csv` (plus optional `--limit` for pulling `complaints_1k.csv` cleanly across the 3 products).
- **Offline fallback check for `complaints_1k.csv` (`Q1 → A`)**: During implementation, we will pull 1,000 real public CFPB rows (~334 per product) from the Search API into `pipelines/data/sample/complaints_1k.csv`. If the VM blocks outbound traffic to `consumerfinance.gov`, we will report that cleanly to the developer immediately rather than silently substituting synthetic data.

---

## 2. Standalone `pipelines/` Package vs. Sharing `backend/`

- **Decision**: Keep `pipelines/` as its own `uv`-managed package with `pipelines/pyproject.toml` and `pipelines/uv.lock` (matching `docs/context/voiceofcustomer-folders-and-deps.md` §§1 & 4).
- **Rationale**: Keeps `backend/Dockerfile` free of heavy `pandas` + `pyarrow` wheels, keeping the web API container small and fast to build on an 8 GB RAM laptop.
- **Schema coupling**: `pipelines/load_postgres.py` executes parameterized SQLAlchemy Core `insert().on_conflict_do_update()` against the table names (`complaints`, `quality_checks`) using `sqlalchemy.Table(..., autoload_with=engine)` or explicit `Table` definitions matching `002-schema` — zero Python import coupling between `pipelines/` and `backend/app/`.

---

## 3. Column Mapping & Type Normalization (`bronze_to_silver.py`)

CFPB CSV headers map cleanly to `002-schema` columns (accepting case/whitespace variants):

| CFPB CSV Header | Silver / DB Column | Cleaning Rule |
|-----------------|--------------------|---------------|
| `Complaint ID` | `complaint_id` | Trim, stringify (`str`), drop row if blank; max 64 chars |
| `Date received` | `date_received` | Parse `YYYY-MM-DD` (or ISO date) via `pd.to_datetime(..., errors="coerce").dt.date`; drop row if `NaT` |
| `Product` | `product` | Trim, filter strictly to configured allowlist (default 3 products) |
| `Sub-product` | `sub_product` | Trim; blank → `None`; cap check (128) |
| `Issue` | `issue` | Trim; drop row if blank; max 255 chars |
| `Sub-issue` | `sub_issue` | Trim; blank → `None`; max 255 chars |
| `Consumer complaint narrative` | `narrative` | Strip outer whitespace; blank → `None` |
| `Company` | `company` | Trim; blank → `None`; max 255 chars |
| `State` | `state` | Trim; blank → `None`; **preserve full territory names** (fits `VARCHAR(64)`) |
| `ZIP code` | `zip_code` | Trim, stringify; blank → `None`; max 16 chars |
| `Submitted via` | `submitted_via` | Trim; blank → `None`; max 64 chars |
| `Company response to consumer` | `company_response` | Trim; blank → `None`; max 128 chars |
| `Timely response?` | `timely_response` | Map `Yes`/`True`/`1` → `True`, `No`/`False`/`0` → `False`, blank → `None`, other → preserved sentinel so quality check flags it or coerced carefully (see §4!) |

- **Deduplication**: `drop_duplicates(subset=["complaint_id"], keep="last")` after sorting/reading deterministically (records count of dropped duplicates in run diagnostics).
- **Important nuance on `timely_response`**: Convert raw values to nullable booleans (`True` / `False` / `None`) in silver, while keeping a `timely_response_invalid_count` diagnostic OR checking `df["timely_response"]` directly before coercion so the 5th quality check (`timely_response_domain`) genuinely detects unexpected strings like `"Maybe"`! Let's capture `raw_timely_invalid_count` inside the cleaning stats dict passed to `quality.py` (AND validate silver values are strictly in `{True, False, None}`). That way invalid values never sneak past silently!

---

## 4. Five Automated Quality Checks & Strict Gate (`Q2 → A`)

Run on the cleaned silver DataFrame (plus cleaning stats), producing **5 rows** in `quality_checks` sharing one `run_id` (UUID4 string):

| # | `check_name` | Threshold | Passes when |
|---|--------------|-----------|-------------|
| 1 | `non_null_required_fields` | `0 nulls` | `complaint_id`, `date_received`, `product`, `issue` have 0 nulls/blanks AND `row_count > 0` |
| 2 | `unique_complaint_id` | `0 duplicates` | `complaint_id` has 0 duplicates in silver |
| 3 | `product_allowlist` | `0 unexpected` | Every `product` is in the configured allowlist |
| 4 | `valid_date_received` | `0 invalid / out-of-range` | Every `date_received` is valid and between `2011-01-01` and today (+1 day timezone buffer) |
| 5 | `timely_response_domain` | `0 invalid values` | `timely_response` values are strictly boolean or null AND `raw_timely_invalid_count == 0` |

- **Strict gate (`Q2 → A`)**:
  1. Always persist all 5 `quality_checks` rows first (so operators can inspect *what* failed in Postgres!).
  2. If `any(not c.passed for c in checks)`, **do NOT upsert into `complaints`**, emit a clear error summary naming the failed checks, and exit with code **`1`** (in `load_postgres.py` / `run.py`).

---

## 5. Embedding-Safe PostgreSQL Upsert (`PIPE-06`, `AC-01`)

- Use PostgreSQL `sqlalchemy.dialects.postgresql.insert(complaints_table)` in batches (e.g., `batch_size=1000`):
  - `ON CONFLICT (complaint_id) DO UPDATE SET` updates ONLY: `date_received`, `product`, `sub_product`, `issue`, `sub_issue`, `narrative`, `company`, `state`, `zip_code`, `submitted_via`, `company_response`, `timely_response`, `updated_at = func.now()`.
  - **Explicitly excludes**: `complaint_id` (conflict key), `embedding` (preserves vectors generated later!), and `ingested_at` (preserves original first-seen timestamp!).
- Never runs `DELETE` or `TRUNCATE` on `complaints`, so `response_plans` (`ON DELETE RESTRICT`) are never endangered.
- Checks table existence (`complaints`, `quality_checks`) before writing; raises actionable `SchemaNotInitializedError("Database schema is not initialized. Run 'alembic upgrade head' first.")` if missing.

---

## 6. Safe Isolated Test DB Strategy

- Same safety rule as `002-schema`: `pipelines/tests/test_idempotent.py` requires an explicit **`TEST_DATABASE_URL`** ending in **`_test`** (zero fallback to `DATABASE_URL`).
- CI (`.github/workflows/ci.yml`) adds a `pipeline` job running `uv sync --locked`, `uv run ruff check .`, and `uv run pytest` against `voc_test` (migrated via `backend/` Alembic `upgrade head` in the job or service step!).
