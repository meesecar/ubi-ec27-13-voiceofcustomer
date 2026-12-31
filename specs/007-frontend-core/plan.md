# Implementation Plan: Frontend Core (`007-frontend-core`)

**Branch**: `007-frontend-core` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Technical Approach
Zero new packages! Reuse installed `react`, `react-router-dom`, `axios`, `recharts`, `typescript`, `vite`, and `eslint`.

## Modules to Add / Update (2 tasks per turn per developer preference)
1. **Backend CORS (`T001` RED → `T002` GREEN)**
   - `backend/tests/test_cors.py` — test preflight `OPTIONS` / `Access-Control-Allow-Origin` for allowed and disallowed origins.
   - `backend/app/config.py` — add `CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost"`.
   - `backend/app/main.py` — register FastAPI `CORSMiddleware`.
2. **API Client & Auth Context (`T003`–`T004`)**
   - `frontend/src/api/types.ts` — TypeScript types mirroring backend Pydantic schemas (`UserPublic`, `TokenResponse`, `TrendsResponse`, `ComplaintListResponse`, `ComplaintDetail`).
   - `frontend/src/api/client.ts` — axios instance reading `import.meta.env.VITE_API_BASE_URL`, request interceptor attaching Bearer token, response interceptor firing `onUnauthorized` on `401`.
   - `frontend/src/auth/AuthContext.tsx` — React context + `useAuth()` hook + `localStorage` persistence + `ProtectedRoute`.
3. **Design System & App Shell (`T005`–`T006`)**
   - `frontend/src/styles/index.css` — clean banking-analytics CSS tokens (palette, typography, cards, buttons, forms, table, drawer, state banners, responsive layout).
   - `frontend/src/components/Layout.tsx` — sidebar/header navigation, user role badge, Sign Out button.
   - `frontend/src/components/StateViews.tsx` — reusable `LoadingState`, `EmptyState`, and `ErrorState` (with Retry button).
   - `frontend/src/pages/LoginPage.tsx` — clean sign-in form with error feedback and demo account hint (no passwords hard-coded!).
4. **Dashboard & Explorer Pages (`T007`–`T008`)**
   - `frontend/src/pages/DashboardPage.tsx` — KPI cards, filter bar, 4 responsive Recharts charts (`AreaChart` by month, `BarChart` by product, `BarChart` by theme, `BarChart` top 10 issues), loading/empty/error states.
   - `frontend/src/pages/ExplorerPage.tsx` — search + filter bar, paged complaints table, row selection opening `ComplaintDetailDrawer.tsx`.
   - `frontend/src/components/ComplaintDetailDrawer.tsx` — slide-over drawer loading `GET /complaints/{id}` (full narrative, themes with method/confidence, response plan badges).
   - `frontend/src/App.tsx` — `BrowserRouter` + `AuthProvider` + routes (`/login`, `/`, `/complaints`, fallback redirect).
5. **Verify & Polish (`T009`–`T010`)**
   - Run `npm run lint`, `npm run build`, backend `ruff check .` + `pytest --cov`.
   - Update `docs/learning-log.md` (CORS, React Context, axios interceptors), commit, push `007-frontend-core`.
