# Implementation Plan: Complaint Theme Tagging (`004-themes`)

**Branch**: `004-themes` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## Summary

Add zero-new-dependency theme tagging inside `pipelines/` plus our 50-row evaluation file in `docs/`:
- **`pipelines/theme_tagger.py`**:
  - Defines our **8 starter banking themes** (`THEME_CATALOG`) with plain-language descriptions and keyword lists.
  - Seeds `themes` idempotently (`ON CONFLICT (name) DO UPDATE` keeping descriptions/keywords fresh, 0 duplicates).
  - Scores each complaint across `issue`, `sub_issue`, and `narrative` (weighting structured `issue` matches slightly higher than body text), saves **all strong matches** (`confidence` in `0.0..1.0`, `method='keyword'`), or falls back to `other_unclassified` (`0.25`) if nothing matched.
  - Optional `--llm-sample N` mode calls local Ollama (`OLLAMA_BASE_URL` / `LLM_MODEL`) via `requests` for a small sample or `other_unclassified`/low-confidence rows, strictly validating the returned theme name against `THEME_CATALOG` and saving with `method='llm'` — falling back safely if Ollama is offline or returns nonsense.
  - Upserts into `complaint_themes` on `(complaint_id, theme_id)` (0 duplicates on re-run) and rebuilds `gold/theme_summary.parquet` with real tagged counts.
- **`docs/theme_labels_50.csv`**: 50 real complaints sampled evenly across our 3 products from `pipelines/data/sample/complaints_1k.csv`, with carefully read & drafted human labels (for developer review/edits!).
- **`pipelines/eval_themes.py`**: Simple offline CLI comparing top-1 predicted theme against `docs/theme_labels_50.csv`, checking every label is valid, printing agreement % (`>= 75%`, `AC-02`), per-theme summary, and mismatches.

## 8 Starter Themes (`Q1 → A`)

| Theme name | Plain meaning |
|------------|---------------|
| `fraud_or_unauthorized` | Stolen card, scam, identity theft, account opened without consent, or unauthorized charge |
| `unexpected_fee` | Late fee, overdraft, annual fee, maintenance fee, or surprise interest/penalty charge |
| `billing_dispute` | Wrong amount charged, double charge, refund not received, or statement error |
| `account_access_or_freeze` | Locked account, frozen funds, hold on deposit, login trouble, or closed-without-warning bank account |
| `payment_or_escrow_issue` | Mortgage/card payment not applied, autopay error, escrow shortage, or payoff problem |
| `customer_service_delay` | Poor support, ignored complaint, long investigation delay, or unkept promise |
| `credit_limit_or_closure` | Credit limit cut, card closed, denied credit line, or application issue |
| `other_unclassified` | Fallback when no specific rule matches clearly |

## Dependencies

**Zero new packages** — reuses `pandas`, `requests`, `sqlalchemy`, `psycopg`, `pydantic-settings`, `typer`, `pytest`, and `ruff` already in `pipelines/pyproject.toml`.

## Test Safety

Database tests in `pipelines/tests/test_theme_tagger.py` reuse the exact `TEST_DATABASE_URL` (`*_test`) safety guard — zero fallback to `DATABASE_URL`, zero Ollama or internet needed.
