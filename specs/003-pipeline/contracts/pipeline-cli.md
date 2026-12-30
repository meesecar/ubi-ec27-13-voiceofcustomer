# Contracts: Pipeline CLI, Config & Quality Gate (`003-pipeline`)

**Feature**: `003-pipeline` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

---

## 1. Environment Variables (`PipelineSettings` via `pydantic-settings`)

| Variable | Default | Notes |
|----------|---------|-------|
| `DATABASE_URL` | *(required unless `--skip-db`)* | Read as `SecretStr`; never printed/logged |
| `CFPB_PRODUCTS` | `Credit card,Mortgage,Checking or savings account` | Comma-separated allowlist |
| `CFPB_FROM_DATE` | `2023-01-01` | Default fetch start date (`Q3 → A`) |
| `TEST_DATABASE_URL` | *(tests only)* | Must end in `_test`; zero fallback to `DATABASE_URL` |

---

## 2. Single-Command CLI (`pipelines/run.py`)

```bash
python run.py [OPTIONS]
```

| Option | Default | Description |
|--------|---------|-------------|
| `--source` | `sample` | `sample` (`data/sample/complaints_1k.csv`), `cfpb` (fetch API → `data/bronze/`), or `file` (uses `--input`) |
| `--input` | `None` | Path to a local CSV file when `--source file` |
| `--products` | `CFPB_PRODUCTS` env | Comma-separated product allowlist override |
| `--from-date` | `CFPB_FROM_DATE` env (`2023-01-01`) | Minimum `date_received` (`YYYY-MM-DD`) when `--source cfpb` |
| `--limit` | `None` | Optional max row cap when `--source cfpb` |
| `--data-dir` | `pipelines/data` (`/app/data` in Docker) | Root folder containing `bronze/`, `silver/`, `gold/`, `sample/` |
| `--skip-db` | `false` | Build bronze/silver/gold and run quality checks without touching Postgres |

### Exit Codes
- `0`: Pipeline completed cleanly (all 5 quality checks passed; complaints upserted unless `--skip-db`).
- `1`: Strict quality gate failed (checks saved to `quality_checks`, `complaints` NOT modified), missing input/columns, fetch error, or uninitialized DB schema.
- `2`: Invalid CLI flag/arguments (Typer default).

---

## 3. Fetch Script CLI (`pipelines/fetch_cfpb.py`)

```bash
python fetch_cfpb.py --products "Credit card,Mortgage,Checking or savings account" \
  --from-date 2023-01-01 --output data/bronze/cfpb_complaints.csv [--limit 1000]
```

- Streams CSV from CFPB public Search API (`format=csv`).
- Prints only row counts, byte counts, and destination path (never secrets).

---

## 4. Quality Check Contract (`pipelines/quality.py`)

Every run produces these 5 checks in `quality_checks`:
1. `non_null_required_fields`
2. `unique_complaint_id`
3. `product_allowlist`
4. `valid_date_received`
5. `timely_response_domain`

Strict gate (`Q2 → A`): if **any** check has `passed = False`, `quality_checks` rows are still persisted, `complaints` is **not** modified, and the CLI exits `1`.
