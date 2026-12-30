# Tasks: Read API (`006-read-api`)

- [X] **T001** *(RED)*: Write offline API tests in `backend/tests/test_read_api_offline.py` (`401` on all 3 routes, `422` invalid pagination/dates, `404` missing complaint, `narrative_preview` truncation, no `embedding` leaked). Run `pytest` and confirm failure. `[READ-01, READ-04..07, AC-11]`
- [X] **T002** *(RED)*: Write live `voc_test` integration tests in `backend/tests/test_read_api_db.py` (filters, deterministic pagination across pages, detail view with themes + response plan summaries, exact **`AC-03`** match against Gold totals including `UNKNOWN` state and top-1 `theme`). `[READ-02..07, AC-03]`
- [X] **T003** *(GREEN)*: Add Pydantic response schemas in `backend/app/schemas/read.py` (and export from `schemas/__init__.py`). `[READ-02..06]`
- [X] **T004** *(GREEN)*: Implement query/aggregation logic in `backend/app/services/complaints_service.py` (shared filter builder, SQL `GROUP BY` trends, window-function top-1 `by_theme`, batched theme fetch for pagination, detail query). `[READ-02..06, AC-03]`
- [X] **T005** *(GREEN)*: Add `backend/app/routers/trends.py` and `backend/app/routers/complaints.py`, wire into `backend/app/main.py`. `[READ-01..06]`
- [X] **T006** *(REFACTOR + VERIFY)*: Run `ruff check .`, offline `pytest --cov` (≥ 60%), and live `pgvector/pgvector:pg16` `voc_test` run of `test_read_api_db.py` (confirm `AC-03` exact match). Update `docs/learning-log.md`. Commit & push `006-read-api`. `[READ-07, AC-03, AC-11]`
