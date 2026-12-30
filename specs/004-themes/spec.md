# Feature Specification: Complaint Theme Tagging & Accuracy Check

**Feature Branch**: `004-themes`

**Created**: 2026-12-30

**Status**: Approved *(clarifications resolved on 2026-12-30; IDs use `THM-01..09` to avoid colliding with assignment IDs `FR-M01..M07`)*

**Input**: User description: "Feature 004-themes from AGENTS.md §7: keyword tagger + LLM on sample; ≥75% agreement on 50 hand labels (AC-02)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tag Complaints Automatically with Clear Themes (Priority: P1)

A developer or analyst runs the theme tagger on loaded complaints. First, it creates (or refreshes) our starter catalog of banking themes inside `themes` without duplicates. Then, it reads each complaint's issue and story text (*narrative*), matches it using simple, explainable keyword rules, and saves the theme link (along with the tagging method `keyword` and a confidence score between 0 and 1) into `complaint_themes`. Re-running the tagger adds zero duplicate links and updates existing tags cleanly.

**Why this priority**: Turns raw complaint text into plain business categories (like `"unexpected fee"` or `"billing dispute"`) that managers can count and chart in later features (`006-read-api`, `007-frontend-core`).

**Independent Test**: Run the keyword tagger twice on a small test batch of complaints in an isolated `_test` database; verify themes are seeded once, complaints get matching theme links with valid scores (0–1), and the second run adds zero duplicates.

**Acceptance Scenarios**:

1. **Given** loaded complaints and an empty `themes` table, **When** the tagger runs, **Then** the **8 focused banking themes** (`unexpected_fee`, `billing_dispute`, `fraud_or_unauthorized`, `account_access_or_freeze`, `payment_or_escrow_issue`, `customer_service_delay`, `credit_limit_or_closure`, `other_unclassified`) are created in `themes`.
2. **Given** a complaint describing an unexpected charge or unauthorized transaction, **When** keyword tagging runs, **Then** the matching theme link is saved in `complaint_themes` with method `keyword` and a confidence score between `0` and `1`.
3. **Given** the tagger has already tagged the complaints once, **When** it runs a second time, **Then** zero duplicate rows are added to `themes` or `complaint_themes`.
4. **Given** a complaint matches multiple themes, **When** tags are saved, **Then** **all strong matches** are saved in `complaint_themes` (with confidence scores `0..1`), while the **top-1 highest-scoring match** is used for `AC-02` accuracy evaluation.

---

### User Story 2 - Optional Local AI Tagging on Sample Stories (Priority: P2)

For tricky or unclear complaints (such as a sample batch or rows where keyword rules had low confidence), the tagger can optionally ask our local AI model to suggest a theme from our allowed theme list and save the result with method `llm`. If the local AI model is offline, unreachable, or returns an unknown theme name, the tagger handles it safely without crashing and falls back cleanly (keeping the keyword label or skipping the AI update). Automated tests simulate the AI model so tests never need internet or a running model.

**Why this priority**: Delivers the "keyword tagger + LLM on sample" requirement from `AGENTS.md` §7 while keeping runtime free, local-first, and offline-testable.

**Independent Test**: Run the optional AI-assisted tagger on a small sample using a simulated model reply (valid theme, invalid theme name, and unreachable service) and verify valid replies save with method `llm` while invalid/offline replies never corrupt existing tags.

**Acceptance Scenarios**:

1. **Given** a small sample of complaints and a reachable local AI model, **When** AI-assisted tagging is enabled, **Then** valid theme suggestions from our catalog are stored with method `llm` and a confidence score between `0` and `1`.
2. **Given** the local AI model returns an invented theme name not in our catalog, **When** the reply is validated, **Then** the invented label is rejected and never saved.
3. **Given** the local AI model is turned off or unreachable, **When** AI-assisted tagging is attempted, **Then** it logs a clear warning and finishes safely without losing keyword tags.

---

### User Story 3 - Measure Accuracy Against 50 Hand-Labeled Stories (Priority: P1)

A reviewer checks whether our theme tagger actually agrees with a human reader. We keep a committed evaluation file of **50 real complaint stories** (`docs/theme_labels_50.csv`) sampled from our bundled `complaints_1k.csv`, each labeled with a human-verified theme. One evaluation command compares our tagger's predictions against those 50 human labels, prints the overall agreement percentage plus a short list of mismatches for inspection, and proves we reach **at least 75% agreement** (`AC-02`).

**Why this priority**: Directly satisfies acceptance criterion **`AC-02`** (≥75% agreement on 50 hand labels).

**Independent Test**: Run the evaluation command against `docs/theme_labels_50.csv` offline and verify it reports total labeled rows (`50`), exact agreement count and percentage (≥ 75%), per-theme breakdown, and exits cleanly.

**Acceptance Scenarios**:

1. **Given** `docs/theme_labels_50.csv` contains 50 real complaints sampled from `complaints_1k.csv` with drafted labels **reviewed by the developer**, **When** the evaluation runs, **Then** it compares top-1 predicted themes to the reviewed labels offline with zero external network calls.
2. **Given** the tagger predictions match at least **38 out of 50** human labels (**≥ 76%**, meeting **≥ 75%**), **When** the evaluation finishes, **Then** it prints the agreement rate, per-theme summary, and passes the `AC-02` check.
3. **Given** agreement falls below 75% during tuning, **When** the evaluation runs, **Then** it clearly lists the disagreements so keyword rules can be improved honestly without hiding misses or weakening the test.

---

### Edge Cases

- What happens when a complaint has **no narrative text** (blank/null)? The tagger still reads its structured `issue` and `sub_issue` text to pick a theme rather than crashing or skipping every short row.
- What happens when a complaint mentions **no known keywords** at all? It receives the fallback catch-all theme (e.g., `other_unclassified`) with a low confidence score so it is still easy to spot for human review or AI tagging.
- What happens when keywords match multiple themes equally? A clear, deterministic tie-break rule (keyword priority/score order) ensures running the tagger twice always gives the exact same result.
- What happens when the tagger runs before the database tables exist? It stops with a clear message telling the operator to initialize the schema first.
- What happens when a complaint in `docs/theme_labels_50.csv` has a typo in its human theme label? The evaluation rejects invalid label names loudly instead of silently counting them as misses or passes.
- What happens when `gold/theme_summary.parquet` is refreshed after tagging? Theme counts in gold summaries match the actual tagged complaints cleanly.

## Requirements *(mandatory)*

### Functional Requirements

- **THM-01**: Seed the starter `themes` catalog idempotently (re-running creates zero duplicates), including plain-language descriptions and matching keyword lists for every theme. *(Owns `themes` catalog deferred from `002-schema`)*
- **THM-02**: Tag complaints deterministically using explainable keyword rules over `issue`, `sub_issue`, and `narrative`, storing each result in `complaint_themes` with method `keyword` and a confidence score between `0` and `1`.
- **THM-03**: Tagging runs MUST be safe to re-run (idempotent upsert on `(complaint_id, theme_id)`), adding zero duplicate rows.
- **THM-04**: Provide an optional local-AI-assisted tagging mode for a small sample or low-confidence complaints, storing valid catalog matches with method `llm` while rejecting invented theme names and degrading safely if the local AI service is unreachable.
- **THM-05**: Provide a committed 50-row human evaluation dataset (`docs/theme_labels_50.csv`) sampled from `pipelines/data/sample/complaints_1k.csv` across all 3 products (`Credit card`, `Mortgage`, `Checking or savings account`). *(Maps to `AC-02`)*
- **THM-06**: Provide an offline evaluation command that scores tagger predictions against `docs/theme_labels_50.csv`, prints agreement percentage (target **≥ 75%**), per-theme counts, and mismatches, and validates every human label exists in the theme catalog. *(Maps to `AC-02`)*
- **THM-07**: Never require paid API keys, cloud services, or internet access to tag via keywords or run the evaluation suite.
- **THM-08**: Update the gold theme summary output (`theme_summary`) to reflect real tagged complaint counts rather than only `"untagged"` when run after tagging.
- **THM-09**: All automated tests (keyword matching, tie-breaking, fallback theme, mocked AI replies/errors, idempotent `_test` DB saving, and `AC-02` evaluation check) MUST run completely offline.

### Key Entities

- **Theme Definition (`themes`)**: A short business category name, plain-language description, and list of matching keywords/phrases.
- **Complaint Theme Tag (`complaint_themes`)**: A link connecting one complaint to a theme, recording whether it was tagged by `keyword` or `llm`, a confidence score (`0` to `1`), and when it was tagged.
- **Hand-Labeled Evaluation Set (`docs/theme_labels_50.csv`)**: 50 real complaints paired with a human-checked theme label used to measure honest tagging accuracy (`AC-02`).
- **Evaluation Report**: Agreement percentage, matched vs. mismatched counts, per-theme breakdown, and pass/fail result against the **75%** bar.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Re-running the theme seeder and keyword tagger **2 consecutive times** adds **0 duplicate** rows in `themes` and `complaint_themes`.
- **SC-002**: Tagging **1,000 complaints** via keyword rules completes in under **15 seconds** locally with **0 external network** calls.
- **SC-003**: Keyword tagger achieves **≥ 75% agreement** (**≥ 38 / 50**) on the committed human-reviewed `docs/theme_labels_50.csv` dataset. *(`AC-02`)*
- **SC-004**: **100%** of simulated local-AI edge cases (valid match, invented label, unreachable service) are handled cleanly with **0 crashes** and **0 corrupted rows**.
- **SC-005**: **100%** of automated tests pass offline (zero Ollama or internet needed).

## Assumptions

- **Zero new dependencies**: Keyword tagging, CSV evaluation, and optional local Ollama HTTP calls can reuse the packages already locked in `pipelines/pyproject.toml` (`pandas`, `requests`, `sqlalchemy`, `psycopg`, `typer`).
- **Schema already ready**: `themes` and `complaint_themes` (with method allowlist `'keyword'`, `'llm'`, `'manual'` and confidence range `0..1`) already exist from `002-schema`.
- **Sample complaints already ready**: `pipelines/data/sample/complaints_1k.csv` contains 1,000 real public US CFPB complaints with narratives across all 3 products from `003-pipeline`.
- **No silent fake accuracy**: Keyword rules must be general business rules (never hard-coded to complaint IDs or exact sentences from the 50 evaluation rows).
