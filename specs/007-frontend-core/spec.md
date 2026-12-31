# Feature Specification: Frontend Core — Login, Dashboard & Explorer (`007-frontend-core`)

**Feature Branch**: `007-frontend-core`

**Created**: 2026-12-30

**Status**: Approved *(recommended Q1–Q3 locked + calm work-queue design direction below; IDs use `UI-01..07`)*

**Input**: User description: "Feature 007-frontend-core from AGENTS.md §7: login, dashboard, explorer; charts + filters + loading/empty/error states."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sign In & Stay Signed In (Priority: P1)

A bank `handler` or `approver` opens the web app and sees a clean **Sign In** page. They enter their email and password. The frontend posts standard form data to `POST /auth/token` (using `VITE_API_BASE_URL`), stores the returned JWT token and safe user profile, and takes them to the **Dashboard**. If the login fails (`401`), they see a friendly error message. Signing out clears the token immediately. Any `401` response from the API logs them out and sends them back to `/login`.

**Why this priority**: Every API route (`GET /trends`, `GET /complaints`, `GET /complaints/{id}`) requires a JWT.

### User Story 2 - View Complaint Trends Dashboard (Priority: P1)

After signing in, the user lands on **`/` (Dashboard)**. They see:
- **KPI cards**: Total complaints, Top product, Top theme, States covered
- **Filter bar**: Product, State, Theme, Date from, Date to, plus a Clear filters button
- **4 interactive Recharts visualizations** powered by `GET /trends`:
  1. Complaints by Month (line/area chart)
  2. Complaints by Product (bar chart)
  3. Complaints by Theme (horizontal bar chart)
  4. Top Issues (horizontal bar chart, top 10)
- Clear **loading**, **empty** (0 matching rows), and **error** (with Retry button) states.

**Why this priority**: Gives managers an instant picture of complaint spikes across products, issues, states, months, and themes.

### User Story 3 - Browse, Search, Filter & Inspect Complaints (Priority: P1)

The user clicks **Explorer** (`/complaints`). They can filter by Product, State, Theme, Date range, and keyword search (`q`), page forward/backward deterministically (`page`, `page_size`), and click any row to open a clean **Detail Drawer / Panel** calling `GET /complaints/{complaint_id}`. The drawer shows the full consumer narrative, every theme tag (with `method` and `confidence` %), and linked response-plan statuses.

**Why this priority**: Handlers need to find and read individual complaints smoothly; this also sets the stage for `009-agent` drafting.

### User Story 4 - Browser-Ready CORS Support (Priority: P1)

The backend allows browser requests from the frontend origin via `CORSMiddleware` configured from `EnvironmentSettings.CORS_ORIGINS` (defaulting to local Vite/Docker origins).

**Why this priority**: Without CORS headers, browsers block `localhost:5173` → `localhost:8000` calls.

## Requirements

- **UI-01**: Zero hard-coded backend URLs — `frontend/src/api/client.ts` reads `import.meta.env.VITE_API_BASE_URL` strictly, attaches `Authorization: Bearer <token>`, and handles `401` by clearing auth state.
- **UI-02**: Clean `AuthContext` (`frontend/src/auth/AuthContext.tsx`) with `login()`, `logout()`, `token`, `user`, and `ProtectedRoute` redirecting guests to `/login`.
- **UI-03**: Top navigation shell (`Layout.tsx`) with links to **Dashboard** (`/`), **Explorer** (`/complaints`), disabled/upcoming badges for **Ask Guidelines** (`008-rag`) and **Approval Queue** (`010-approval`), signed-in user badge (`role`), and Sign Out button.
- **UI-04**: **DashboardPage** (`/`) with KPI cards, filter bar populated from `available_filters`, 4 Recharts charts (`by_month`, `by_product`, `by_theme`, `by_issue`), plus loading / empty / error + Retry states.
- **UI-05**: **ExplorerPage** (`/complaints`) with search + filters, paged table (`Previous` / `Next`, page count), row click opening **ComplaintDetailDrawer** (`GET /complaints/{id}`), plus loading / empty / error + Retry states.
- **UI-06**: Backend `CORSMiddleware` configured from `CORS_ORIGINS` in `EnvironmentSettings`, with an offline pytest verifying preflight/CORS headers.
- **UI-07**: `npm run lint` (`eslint .`) and `npm run build` (`tsc --noEmit && vite build`) pass cleanly with zero new packages, and backend `ruff` + `pytest` stay green (≥ 60% coverage).

## Open Design Questions (quick confirm before coding)

1. **Where to store the JWT in the browser**: `localStorage` so refreshing the page keeps you logged in during a demo *(Recommended)* — or in-memory React state only (safer against XSS, but forces re-login on page refresh)?
2. **Backend CORS setting**: Add `CORS_ORIGINS` env var with safe local defaults (`http://localhost:5173`, `http://localhost:3000`, `http://localhost`) *(Recommended)*?
3. **Theme style**: Clean light slate & navy banking dashboard with soft borders and clear chart colors *(Recommended)* — or dark mode?

## Success Criteria

- **SC-001**: `npm run lint` and `npm run build` pass with zero TypeScript or ESLint errors.
- **SC-002**: Zero hard-coded API URLs in `frontend/src/`.
- **SC-003**: Every data screen handles **loading**, **empty**, and **error + Retry** cleanly.
- **SC-004**: Backend CORS test passes and coverage remains ≥ 60%.
- **SC-005**: Browser smoke test (or live check) confirms login → dashboard → explorer → detail flow renders cleanly.

## Visual Direction (Calm Work Queue)

- **Inspiration**: Linear (dense, quiet lists with small status markers for Explorer), Sentry (grouped issues → trend → drill into trace/detail), Stripe (clear filters, tables, financial status badges), Front (complaint on one side, draft reply on the other).
- **Colors**:
  - Background: `#F5F7F8`
  - Panels: `#FFFFFF`
  - Text: `#17212B`
  - Primary blue: `#1F5AA6`
  - Amber (`draft`): `#B7791F`
  - Green (`ready_to_send`): `#23704A`
- **Typography**: `Public Sans` (suited to US CFPB public data) with `tabular-nums` in tables, counts, and metrics.
- **Signature element**: Unmissable approval strip on every response plan (e.g., `"Draft: needs team lead approval"` in amber, `"Ready to send: approved by team lead"` in green).
