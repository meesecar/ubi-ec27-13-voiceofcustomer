# Implementation Plan: Read API (`006-read-api`)

**Branch**: `006-read-api` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Technical Approach
Zero new dependencies! Reuse FastAPI, SQLAlchemy 2, Pydantic v2, and `get_current_user` / `get_db` from `005-auth`.

## Modules to Add / Update
1. **`backend/app/schemas/read.py`** (update `schemas/__init__.py`)
   - `TrendBucket(label: str, count: int)`
   - `FilterOptions(products: list[str], states: list[str], themes: list[str])`
   - `TrendsResponse(total_complaints, by_product, by_issue, by_state, by_month, by_theme, available_filters)`
   - `ComplaintThemeDetail(name: str, method: str, confidence: float)`
   - `ComplaintSummary(...)` (with `narrative_preview`, `themes: list[str]`, no `embedding`)
   - `ComplaintListResponse(items, total, page, page_size, total_pages)`
   - `ResponsePlanBrief(id, status, created_at, decided_at)`
   - `ComplaintDetail(...)` (full `narrative`, `themes: list[ComplaintThemeDetail]`, `response_plans: list[ResponsePlanBrief]`)
2. **`backend/app/services/complaints_service.py`**
   - Shared `apply_complaint_filters(stmt, filters)` helper used by both `get_trends()` and `list_complaints()` so totals always agree.
   - `get_trends(db, filters, top_issues)` using SQL `GROUP BY` aggregations + PostgreSQL `DISTINCT ON` / window `row_number()` (portable SQL `ROW_NUMBER() OVER (PARTITION BY complaint_id ORDER BY confidence DESC, themes.name ASC)`) for top-1 theme counts so it works cleanly and matches `pipelines/theme_tagger.py`.
   - `list_complaints(db, filters, page, page_size)` with `COUNT(*)` + deterministic `ORDER BY date_received DESC, complaint_id DESC` + `LIMIT/OFFSET` + batched theme lookup (no N+1 query).
   - `get_complaint_detail(db, complaint_id)` returning full complaint + themes + response plan summaries (or `None`).
3. **`backend/app/routers/trends.py`** — `GET /trends` (protected by `get_current_user`).
4. **`backend/app/routers/complaints.py`** — `GET /complaints` and `GET /complaints/{complaint_id}` (protected by `get_current_user`).
5. **`backend/app/main.py`** — wire `trends_router` and `complaints_router`.
6. **Tests**
   - `backend/tests/test_read_api_offline.py` — fast offline tests (no Postgres needed) covering `401` guards, query validation (`422`), `404` envelope, response schema (no `embedding`), and `narrative_preview` truncation.
   - `backend/tests/test_read_api_db.py` — live `voc_test` Postgres tests (using explicit `TEST_DATABASE_URL` ending in `_test`, skipped cleanly when unset) verifying filters, deterministic pagination, theme joins, and **`AC-03`** reconciliation against `silver_to_gold` / `theme_tagger` counts!
   - Update `.github/workflows/ci.yml`? Existing `backend` CI job already runs `pytest --cov` against migrated `voc_test`, so `test_read_api_db.py` runs automatically in CI!
7. **Docs**
   - Append pagination (`LIMIT`/`OFFSET` + stable sort) and SQL `GROUP BY` aggregation notes to `docs/learning-log.md`.

## Security & Hygiene
- Parameterized SQLAlchemy queries everywhere (safe against SQL injection, including `q` search with escaped `%`/`_` or safe `ilike`).
- Never select or serialize `Complaint.embedding`.
- Enforce `date_from <= date_to` (`422` if reversed).
