# Tasks: Frontend Core (`007-frontend-core`)

*(Pacing: 2 tasks per turn so developer can steer and ask questions.)*

- [X] **T001** *(RED)*: Add `backend/tests/test_cors.py` testing CORS preflight headers for allowed vs. disallowed origins. Run `pytest` and confirm failure. `[UI-06]`
- [X] **T002** *(GREEN)*: Add `CORS_ORIGINS` to `backend/app/config.py` and register `CORSMiddleware` in `backend/app/main.py`. Verify `test_cors.py` passes and `ruff` is clean. `[UI-06, UI-07]`
- [X] **T003**: Create `frontend/src/api/types.ts` and `frontend/src/api/client.ts` (strict `VITE_API_BASE_URL`, axios Bearer interceptor, `401` handler). `[UI-01]`
- [X] **T004**: Create `frontend/src/auth/AuthContext.tsx` (`login`, `logout`, `localStorage` session, `ProtectedRoute`). `[UI-02]`
- [X] **T005**: Update `frontend/src/styles/index.css` and add `frontend/src/components/Layout.tsx` + `frontend/src/components/StateViews.tsx`. `[UI-03]`
- [X] **T006**: Build `frontend/src/pages/LoginPage.tsx` (form login, error display, no hard-coded passwords). `[UI-02]`
- [X] **T007**: Build `frontend/src/pages/DashboardPage.tsx` (KPI cards, filters, 4 Recharts charts, loading/empty/error states). `[UI-04]`
- [X] **T008**: Build `frontend/src/pages/ExplorerPage.tsx` + `frontend/src/components/ComplaintDetailDrawer.tsx` + wire routes in `frontend/src/App.tsx`. `[UI-05]`
- [X] **T009**: Run `npm run lint`, `npm run build`, backend `ruff check .`, and `pytest --cov` (≥ 60%). Fix any issues. `[UI-07]`
- [X] **T010**: Append new concepts to `docs/learning-log.md`, commit, and push `007-frontend-core`. `[UI-07]`
