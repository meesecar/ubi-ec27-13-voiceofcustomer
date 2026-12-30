# Feature Specification: Read API — Trends, Explorer & Detail (`006-read-api`)

**Feature Branch**: `006-read-api`

**Created**: 2026-12-30

**Status**: Approved *(recommended Q1–Q3 applied; IDs use `READ-01..07` to avoid colliding with `FR-M01..M07`)*

**Input**: User description: "Feature 006-read-api from AGENTS.md §7: GET /trends, GET /complaints, pagination; totals match Gold tables (AC-03)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - View Complaint Trends Matching Gold Tables (Priority: P1)

A signed-in `handler` or `approver` opens the dashboard. The frontend calls `GET /trends` (with optional filters for `product`, `issue`, `state`, `theme`, `date_from`, `date_to`) and receives counts grouped by product, issue, state, month, and theme. When unfiltered, the totals match the pipeline's Gold Parquet summaries (`gold/monthly_issue_trends.parquet` and `gold/theme_summary.parquet`) to the exact single complaint (**`AC-03`**).

**Why this priority**: Proves the dashboard charts reflect real, trustworthy numbers straight from PostgreSQL.

**Independent Test**: Load `complaints_1k.csv` into `voc_test` with `003-pipeline` and tag with `004-themes`, call `GET /trends` as a signed-in user, and assert `total_complaints`, `by_product`, `by_state`, `by_month`, and `by_theme` match the Gold summary files exactly.

### User Story 2 - Browse, Filter, and Page Through Complaints (Priority: P1)

A signed-in user opens the Complaint Explorer and calls `GET /complaints` with optional filters (`product`, `issue`, `state`, `theme`, `q`, `date_from`, `date_to`) and pagination (`page`, `page_size`). Rows always come back in a stable order (`date_received DESC, complaint_id DESC`) so moving from page 1 to page 2 never skips or duplicates a complaint.

**Why this priority**: Staff need to narrow down thousands of complaints quickly without loading everything at once.

**Independent Test**: Call `GET /complaints?page=1&page_size=2` and `page=2&page_size=2` plus filtered queries, verifying `total`, `total_pages`, non-overlapping IDs, and matching filter results.

### User Story 3 - Open One Complaint's Full Details (Priority: P2)

A signed-in user clicks a row to read the full story. The frontend calls `GET /complaints/{complaint_id}` and gets the full narrative, every theme tag (with `method` and `confidence`), and any linked response-plan statuses. Unknown IDs return a clean `404` error envelope.

**Why this priority**: Needed by the Explorer drawer (`007-frontend-core`) and the AI response agent (`009-agent`).

**Independent Test**: Request a real seeded ID (`200` with full narrative + themes) and a missing ID (`404` uniform error JSON).

### User Story 4 - Require Login for All Read Routes (Priority: P1)

Unauthenticated callers hitting `GET /trends`, `GET /complaints`, or `GET /complaints/{complaint_id}` receive `401 Unauthorized` (`AC-11`). Both `handler` and `approver` roles may read these endpoints.

**Why this priority**: Keeps customer complaint data behind JWT auth.

## Requirements

- **READ-01**: All read endpoints require a valid JWT via `get_current_user` (both `handler` and `approver` allowed; missing/invalid token returns `401`).
- **READ-02**: `GET /trends` accepts optional filters `product`, `issue`, `state`, `theme`, `date_from`, `date_to`, and `top_issues` (default `20`, range `1..100`). Returns `{total_complaints, by_product, by_issue, by_state, by_month, by_theme, available_filters}` where `NULL` states are grouped as `"UNKNOWN"` to match Gold `monthly_issue_trends`.
- **READ-03**: `by_theme` counts each matching complaint under its **top-1** theme (highest `confidence`, tie-broken by `theme.name ASC`; untagged complaints grouped as `"untagged"`), so unfiltered `by_theme` sums match `gold/theme_summary.parquet` and `total_complaints` (**`AC-03`**).
- **READ-04**: `GET /complaints` accepts the same filters plus `q` (case-insensitive substring match on `complaint_id`, `issue`, `company`, or `narrative`), `page` (default `1`, `>= 1`), and `page_size` (default `25`, `1..100`). Returns `{items, total, page, page_size, total_pages}` ordered by `date_received DESC, complaint_id DESC`.
- **READ-05**: Each item in `GET /complaints` includes safe display fields (`complaint_id`, `date_received`, `product`, `sub_product`, `issue`, `sub_issue`, `company`, `state`, `zip_code`, `submitted_via`, `company_response`, `timely_response`, `narrative_preview`, `themes`). It never returns the 768-float `embedding` vector.
- **READ-06**: `GET /complaints/{complaint_id}` returns full complaint details including complete `narrative`, `themes: [{name, method, confidence}]`, and `response_plans: [{id, status, created_at, decided_at}]`, or `404` error envelope if missing.
- **READ-07**: Automated tests prove: `401` on unauthenticated calls, filter + pagination correctness, `404` on unknown ID, and exact **`AC-03`** reconciliation against Gold Parquet tables on live `voc_test`. Backend line coverage remains ≥ 60%.

## Open Design Questions (quick confirm before coding)

1. **`by_theme` rule**: Should `by_theme` use each complaint's **top-1** theme (matches `gold/theme_summary.parquet` & sums to `total_complaints`) — **(Recommended: Yes, top-1)** — or count every assigned theme?
2. **`available_filters` on `GET /trends`**: Include distinct `{products, states, themes}` inside `GET /trends` so the frontend dropdowns load in one request — **(Recommended: Yes)** — or add a separate `GET /filters` route?
3. **Narrative length in list view**: Return a short `narrative_preview` (first 240 chars) on `GET /complaints` and the full `narrative` on `GET /complaints/{id}` — **(Recommended: Yes)** — to keep pages fast?

## Success Criteria

- **SC-001**: Unfiltered `GET /trends` matches Gold `monthly_issue_trends.parquet` and `theme_summary.parquet` totals exactly on `voc_test` (`AC-03`).
- **SC-002**: `GET /complaints` pagination is deterministic (0 overlaps, 0 gaps across pages) and rejects invalid `page < 1` or `page_size > 100` with `422`.
- **SC-003**: `GET /complaints/{id}` returns `404` with uniform error JSON when missing and never exposes `embedding`.
- **SC-004**: Missing/bad JWT returns `401` on all three endpoints (`AC-11`).
- **SC-005**: Backend line coverage stays ≥ 60% and `ruff check .` is clean.
