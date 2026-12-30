---

description: "Simple TDD task list for 004-themes (6 focused tasks, 0 new deps)"
---

# Tasks: Complaint Theme Tagging (`004-themes`)

**Input**: [spec.md](./spec.md), [plan.md](./plan.md)

**New packages needed**: **None** (reuses `pipelines/pyproject.toml`).

## Format: `[ID] [P?] [Story?] Description with file path [THM/AC tags]`

- [X] T001 Write failing offline tests in `pipelines/tests/test_theme_tagger.py` covering: all 8 themes, keyword matching, blank narrative fallback (uses `issue`), `other_unclassified` fallback, deterministic tie-breaking, multiple matches saved + top-1 sorted first, mocked local AI replies (valid `llm`, invented theme rejected, offline Ollama safe fallback), and idempotent `_test` DB upsert into `themes` + `complaint_themes` `[THM-01..04, THM-07, THM-09]`
- [X] T002 [US1, US2] Implement `pipelines/theme_tagger.py` (8-theme catalog, keyword scorer, optional Ollama HTTP helper with strict allowlist check, idempotent Postgres seed/upsert, real `theme_summary.parquet` builder, Typer CLI) until `T001` passes `[THM-01..04, THM-08]`
- [X] T003 [US3] Select 50 real complaints balanced across the 3 products from `pipelines/data/sample/complaints_1k.csv`, read each narrative carefully, and write `docs/theme_labels_50.csv` with drafted human-style theme labels for developer review `[THM-05, AC-02]`
- [X] T004 [US3] Write failing offline evaluation tests in `pipelines/tests/test_eval_themes.py` (invalid label error, exact agreement % calculation, pass/fail against 75% bar, mismatch listing) `[THM-06, THM-09, AC-02]`
- [X] T005 [US3] Implement `pipelines/eval_themes.py`, score `docs/theme_labels_50.csv` honestly, tune general keyword rules only (never hard-coding IDs/sentences) if below 75%, and verify **≥ 75%** top-1 agreement (`AC-02` → **42/50 = 84.0%**) `[THM-06, AC-02]`
- [X] T006 Update `pipelines/Dockerfile` (copy `theme_tagger.py`, `eval_themes.py`), `docs/learning-log.md` (`keyword rules vs LLM tagging`, `human eval set`), run `ruff check .` + full `pytest` against `voc_test`, push `004-themes`, and verify CI green `[THM-07, THM-09, AC-02]`
