# Data Model: Medallion Files & DB Mappings (`003-pipeline`)

**Feature**: `003-pipeline` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## 1. Medallion Data Flow

```text
CFPB Search API / sample CSV
            │
            ▼
  [BRONZE] pipelines/data/bronze/cfpb_complaints.csv   (gitignored; raw CSV)
            │   (normalize, filter 3 products, type, trim, dedup)
            ▼
  [SILVER] pipelines/data/silver/complaints.parquet    (gitignored; typed Parquet)
       ┌────┴────────────────────────────────────────┐
       ▼                                             ▼
  [GOLD] pipelines/data/gold/                   [QUALITY] 5 checks
    ├── monthly_issue_trends.parquet              │
    └── theme_summary.parquet                     ▼
                                          quality_checks (Postgres)
                                                  │
                                          strict gate: all passed?
                                             ├── NO  → exit 1 (skip load)
                                             └── YES → upsert complaints (Postgres)
```

---

## 2. Silver Schema (`pipelines/data/silver/complaints.parquet`)

Exact match to `complaints` table from `002-schema` (excluding DB-managed `embedding`, `ingested_at`, `updated_at`).

| Column | Arrow / Pandas Type | Nullable | Max Length / Rule |
|--------|---------------------|----------|-------------------|
| `complaint_id` | `string` | NO | ≤ 64 chars, unique |
| `date_received` | `date32` (`datetime.date`) | NO | valid calendar date |
| `product` | `string` | NO | ≤ 128 chars, in allowlist |
| `sub_product` | `string` | YES | ≤ 128 chars |
| `issue` | `string` | NO | ≤ 255 chars |
| `sub_issue` | `string` | YES | ≤ 255 chars |
| `narrative` | `string` | YES | trimmed text |
| `company` | `string` | YES | ≤ 255 chars |
| `state` | `string` | YES | ≤ 64 chars (full territory names preserved) |
| `zip_code` | `string` | YES | ≤ 16 chars |
| `submitted_via` | `string` | YES | ≤ 64 chars |
| `company_response` | `string` | YES | ≤ 128 chars |
| `timely_response` | `boolean` | YES | `True` / `False` / `None` |

---

## 3. Gold Schemas (`pipelines/data/gold/*.parquet`)

### `monthly_issue_trends.parquet`
Supports `006-read-api` reconciliation (`AC-03`). Sum of `complaint_count` MUST equal exact silver row count (`SC-004`).

| Column | Type | Notes |
|--------|------|-------|
| `month` | `string` (`YYYY-MM`) | First day formatted `YYYY-MM` from `date_received` |
| `product` | `string` | One of the allowlisted products |
| `issue` | `string` | Complaint issue |
| `state` | `string` | Two-letter/territory name, or `'UNKNOWN'` for null state |
| `complaint_count` | `int64` | Count of silver complaints in this bucket |

### `theme_summary.parquet`
Schema placeholder ready for `004-themes` (populated with `"untagged"` / `003-pipeline` baseline row count so `gold` always contains both files cleanly).

| Column | Type | Notes |
|--------|------|-------|
| `theme` | `string` | `'untagged'` until `004-themes` tags rows |
| `product` | `string` | Allowlisted product |
| `complaint_count` | `int64` | Count of silver complaints per product |

---

## 4. PostgreSQL Targets (reused from `002-schema`)

- **`quality_checks`**: receives 5 rows per run (`run_id`, `check_name`, `passed`, `metric_value`, `threshold`, `details`, `executed_at`).
- **`complaints`**: receives batched `INSERT ... ON CONFLICT (complaint_id) DO UPDATE` **excluding** `embedding` and `ingested_at`.
