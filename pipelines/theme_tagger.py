"""Keyword + optional local Ollama theme tagger for complaints (T002)."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import typer
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Engine,
    Float,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    func,
    inspect,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB, insert


@dataclass(frozen=True)
class ThemeDefinition:
    """One business theme category, its plain meaning, and keyword rules."""

    name: str
    description: str
    keywords: tuple[str, ...]
    priority: int  # Lower number wins ties deterministically.


@dataclass(frozen=True)
class ThemeMatch:
    """One predicted theme link ready to save into complaint_themes."""

    theme: str
    method: str  # 'keyword' | 'llm' | 'manual'
    confidence: float


# Eight general banking themes covering Credit card, Mortgage, and Checking/savings accounts.
THEME_CATALOG: tuple[ThemeDefinition, ...] = (
    ThemeDefinition(
        name="fraud_or_unauthorized",
        description="Scams, identity theft, stolen cards, or unauthorized accounts/charges.",
        keywords=(
            "fraud",
            "fraudulent",
            "scam",
            "scammed",
            "unauthorized",
            "not authorized",
            "did not purchase",
            "hacked",
            "identity theft",
            "stolen card",
            "without my consent",
            "without my permission",
            "did not authorize",
            "didn't authorize",
            "compromised",
            "impersonation",
            "phishing",
            "account takeover",
        ),
        priority=1,
    ),
    ThemeDefinition(
        name="unexpected_fee",
        description="Surprise late, overdraft, annual, or maintenance fees and interest penalties.",
        keywords=(
            "fee",
            "fees",
            "late fee",
            "overdraft",
            "annual fee",
            "maintenance fee",
            "penalty",
            "interest charge",
            "deferred interest",
            "too much interest",
            "interest withheld",
            "finance charge",
            "fees or interest",
            "nsf",
        ),
        priority=2,
    ),
    ThemeDefinition(
        name="billing_dispute",
        description="Wrong bill amounts, double charges, missing refunds, or merchant disputes.",
        keywords=(
            "billing dispute",
            "dispute",
            "charged twice",
            "double charge",
            "wrong amount",
            "incorrect charge",
            "overcharged",
            "refund",
            "chargeback",
            "statement error",
            "billing error",
            "purchase shown on your statement",
            "credit not applied",
            "merchant",
        ),
        priority=3,
    ),
    ThemeDefinition(
        name="account_access_or_freeze",
        description="Locked or frozen accounts, deposit holds, login issues, or closed accounts.",
        keywords=(
            "frozen",
            "freeze",
            "locked",
            "account access",
            "unable to access",
            "cannot access",
            "can't access",
            "hold",
            "held my funds",
            "funds on hold",
            "unusable",
            "closing an account",
            "closed my account",
            "company closed your account",
            "can't close your account",
            "account closure",
            "suspended",
        ),
        priority=4,
    ),
    ThemeDefinition(
        name="payment_or_escrow_issue",
        description="Payment posting errors, autopay issues, escrow shortages, or payoffs.",
        keywords=(
            "escrow",
            "mortgage",
            "autopay",
            "auto pay",
            "balance transfer",
            "payment process",
            "trouble during payment",
            "payment not applied",
            "misapplied",
            "payoff",
            "loan modification",
            "forbearance",
            "foreclosure",
            "applying for a mortgage",
            "closing on a mortgage",
            "struggling to pay",
            "servicing",
        ),
        priority=5,
    ),
    ThemeDefinition(
        name="credit_limit_or_closure",
        description="Credit limit cuts, card closures, denied applications, or card terms changes.",
        keywords=(
            "credit limit",
            "lowered my credit",
            "limit reduced",
            "limit decrease",
            "getting a credit card",
            "closing your credit card",
            "card was closed",
            "closed my card",
            "denied my application",
            "credit application",
            "apr increase",
            "rewards",
            "advertising and marketing",
        ),
        priority=6,
    ),
    ThemeDefinition(
        name="customer_service_delay",
        description="Poor support, ignored calls/messages, slow investigations, or delays.",
        keywords=(
            "problem with customer service",
            "customer service",
            "rude",
            "no response",
            "ignored",
            "runaround",
            "kept waiting",
            "weeks without",
            "no resolution",
            "unresponsive",
            "poor service",
            "escalated",
            "hung up",
            "multiple calls",
            "delay",
        ),
        priority=7,
    ),
    ThemeDefinition(
        name="other_unclassified",
        description="Fallback category when no specific theme keywords matched clearly.",
        keywords=(),
        priority=99,
    ),
)

VALID_THEME_NAMES = {item.name for item in THEME_CATALOG}

# Compile word-boundary regexes once so short words like "fee" never match "coffee".
_COMPILED_RULES: dict[str, tuple[re.Pattern[str], ...]] = {
    item.name: tuple(re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE) for kw in item.keywords)
    for item in THEME_CATALOG
    if item.keywords
}
_PRIORITY_MAP = {item.name: item.priority for item in THEME_CATALOG}

_metadata = MetaData()
themes_table = Table(
    "themes",
    _metadata,
    Column("id", BigInteger, primary_key=True),
    Column("name", String(128), unique=True, nullable=False),
    Column("description", Text, nullable=True),
    Column("keywords", JSONB, nullable=False),
)
complaint_themes_table = Table(
    "complaint_themes",
    _metadata,
    Column("complaint_id", String(64), primary_key=True),
    Column("theme_id", BigInteger, primary_key=True),
    Column("method", String(32), nullable=False),
    Column("confidence", Float(precision=53), nullable=False),
    Column("tagged_at", DateTime(timezone=True), nullable=False),
)
complaints_table = Table(
    "complaints",
    _metadata,
    Column("complaint_id", String(64), primary_key=True),
    Column("product", String(128), nullable=False),
    Column("issue", String(255), nullable=False),
    Column("sub_issue", String(255), nullable=True),
    Column("narrative", Text, nullable=True),
)


class ThemeSettings(BaseSettings):
    """Environment settings for optional DB and local Ollama tagging."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: SecretStr | None = None
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_MODEL: str = "llama3.2:3b"


class SchemaNotInitializedError(RuntimeError):
    """Raised when required schema tables do not exist yet."""


def _as_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if pd.isna(value):
        return ""
    return str(value).strip()


def classify_complaint(
    issue: str | None,
    sub_issue: str | None,
    narrative: str | None,
) -> list[ThemeMatch]:
    """Return sorted keyword theme matches (index 0 is always the top-1 guess)."""
    structured_text = " ".join(part for part in (_as_text(issue), _as_text(sub_issue)) if part)
    story_text = _as_text(narrative)

    scored: list[tuple[float, int, str]] = []
    for item in THEME_CATALOG:
        patterns = _COMPILED_RULES.get(item.name)
        if not patterns:
            continue

        score = 0.0
        for pattern in patterns:
            if structured_text and pattern.search(structured_text):
                score += 2.0
            if story_text and pattern.search(story_text):
                score += 1.0

        if score > 0.0:
            confidence = min(0.95, round(0.45 + score * 0.12, 2))
            scored.append((confidence, _PRIORITY_MAP[item.name], item.name))

    if not scored:
        return [ThemeMatch(theme="other_unclassified", method="keyword", confidence=0.25)]

    scored.sort(key=lambda row: (-row[0], row[1]))
    return [
        ThemeMatch(theme=name, method="keyword", confidence=confidence)
        for confidence, _, name in scored
    ]


def suggest_theme_with_ollama(
    issue: str | None,
    sub_issue: str | None,
    narrative: str | None,
    ollama_base_url: str,
    model: str,
    timeout: int = 15,
    session: requests.Session | None = None,
) -> ThemeMatch | None:
    """Ask a local Ollama model for one theme name; return None if invalid or offline."""
    allowed_list = ", ".join(sorted(VALID_THEME_NAMES))
    prompt = (
        "Pick the single best theme name for this bank complaint.\n"
        f"Allowed themes: {allowed_list}\n"
        f"Issue: {issue or ''}\n"
        f"Sub-issue: {sub_issue or ''}\n"
        f"Story: {(narrative or '')[:600]}\n"
        "Reply with ONLY one exact theme name from the allowed list."
    )
    client = session if session is not None else requests.Session()
    url = f"{ollama_base_url.rstrip('/')}/api/generate"
    try:
        response = client.post(
            url,
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=timeout,
        )
        response.raise_for_status()
        raw_reply = str(response.json().get("response", "")).strip().lower()
        cleaned = re.sub(r"[^a-z0-9_]", "", raw_reply)
        if cleaned not in VALID_THEME_NAMES:
            return None
        return ThemeMatch(theme=cleaned, method="llm", confidence=0.75)
    except (requests.RequestException, ValueError, KeyError):
        return None


def seed_themes(engine: Engine) -> dict[str, int]:
    """Insert or update all 8 starter themes idempotently and return {name: id}."""
    base_stmt = insert(themes_table)
    upsert_stmt = base_stmt.on_conflict_do_update(
        index_elements=["name"],
        set_={
            "description": base_stmt.excluded.description,
            "keywords": base_stmt.excluded.keywords,
        },
    )
    rows = [
        {
            "name": item.name,
            "description": item.description,
            "keywords": list(item.keywords),
        }
        for item in THEME_CATALOG
    ]
    with engine.begin() as conn:
        conn.execute(upsert_stmt, rows)
        mapping = conn.execute(select(themes_table.c.name, themes_table.c.id)).all()
    return {name: theme_id for name, theme_id in mapping}


def write_theme_summary_gold(silver_df: pd.DataFrame, output_path: Path) -> pd.DataFrame:
    """Write real top-1 theme counts per product into gold/theme_summary.parquet."""
    if silver_df.empty:
        summary_df = pd.DataFrame(columns=["theme", "product", "complaint_count"])
    else:
        working = silver_df.copy()
        working["theme"] = [
            classify_complaint(
                row.get("issue"),
                row.get("sub_issue"),
                row.get("narrative"),
            )[0].theme
            for row in working.to_dict(orient="records")
        ]
        summary_df = (
            working.groupby(["theme", "product"], as_index=False)
            .size()
            .rename(columns={"size": "complaint_count"})
            .sort_values(["theme", "product"])
            .reset_index(drop=True)
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_parquet(output_path, index=False)
    return summary_df


def tag_complaints_in_db(
    engine: Engine,
    llm_sample: int = 0,
    ollama_base_url: str = "http://localhost:11434",
    llm_model: str = "llama3.2:3b",
) -> dict[str, int]:
    """Seed themes, keyword-tag all complaints idempotently, and optionally run Ollama on sample."""
    existing_tables = set(inspect(engine).get_table_names())
    missing = [
        name for name in ("complaints", "themes", "complaint_themes") if name not in existing_tables
    ]
    if missing:
        raise SchemaNotInitializedError(
            f"Database schema is not initialized (missing {missing}). "
            "Run 'alembic upgrade head' first."
        )

    theme_ids = seed_themes(engine)

    with engine.connect() as conn:
        rows = conn.execute(
            select(
                complaints_table.c.complaint_id,
                complaints_table.c.issue,
                complaints_table.c.sub_issue,
                complaints_table.c.narrative,
            )
        ).all()

    link_rows: list[dict[str, Any]] = []
    candidates_for_llm: list[tuple[float, Any]] = []

    for row in rows:
        matches = classify_complaint(row.issue, row.sub_issue, row.narrative)
        candidates_for_llm.append((matches[0].confidence, row))
        for match in matches:
            link_rows.append(
                {
                    "complaint_id": row.complaint_id,
                    "theme_id": theme_ids[match.theme],
                    "method": match.method,
                    "confidence": match.confidence,
                }
            )

    llm_tagged = 0
    if llm_sample > 0:
        # Ask the local AI only on the lowest-confidence stories first.
        candidates_for_llm.sort(key=lambda pair: (pair[0], pair[1].complaint_id))
        for _, row in candidates_for_llm[:llm_sample]:
            llm_match = suggest_theme_with_ollama(
                issue=row.issue,
                sub_issue=row.sub_issue,
                narrative=row.narrative,
                ollama_base_url=ollama_base_url,
                model=llm_model,
            )
            if llm_match is not None:
                link_rows.append(
                    {
                        "complaint_id": row.complaint_id,
                        "theme_id": theme_ids[llm_match.theme],
                        "method": llm_match.method,
                        "confidence": llm_match.confidence,
                    }
                )
                llm_tagged += 1

    # Deduplicate (complaint_id, theme_id) within one batch so Postgres upsert stays happy.
    deduped: dict[tuple[str, int], dict[str, Any]] = {}
    for item in link_rows:
        deduped[(item["complaint_id"], item["theme_id"])] = item
    final_rows = list(deduped.values())

    if final_rows:
        base_stmt = insert(complaint_themes_table)
        upsert_stmt = base_stmt.on_conflict_do_update(
            index_elements=["complaint_id", "theme_id"],
            set_={
                "method": base_stmt.excluded.method,
                "confidence": base_stmt.excluded.confidence,
                "tagged_at": func.now(),
            },
        )
        with engine.begin() as conn:
            conn.execute(upsert_stmt, final_rows)

    return {
        "themes_seeded": len(theme_ids),
        "complaints_tagged": len(rows),
        "links_upserted": len(final_rows),
        "llm_tagged": llm_tagged,
    }


app = typer.Typer(add_completion=False, help="Seed themes and tag complaints.")


@app.command()
def main(
    database_url: str | None = typer.Option(
        None, "--database-url", help="Optional DB URL override (defaults to DATABASE_URL env)."
    ),
    llm_sample: int = typer.Option(
        0, "--llm-sample", help="Optional number of low-confidence rows to send to local Ollama."
    ),
    ollama_url: str | None = typer.Option(None, help="Ollama base URL override."),
    llm_model: str | None = typer.Option(None, help="Ollama model name override."),
) -> None:
    """Seed the 8 themes and tag all complaints in PostgreSQL."""
    settings = ThemeSettings()
    resolved_url = database_url or (
        settings.DATABASE_URL.get_secret_value() if settings.DATABASE_URL is not None else None
    )
    if not resolved_url:
        typer.echo("DATABASE_URL is required.", err=True)
        raise typer.Exit(code=1)

    engine = create_engine(resolved_url, pool_pre_ping=True)
    try:
        summary = tag_complaints_in_db(
            engine=engine,
            llm_sample=llm_sample,
            ollama_base_url=ollama_url or settings.OLLAMA_BASE_URL,
            llm_model=llm_model or settings.LLM_MODEL,
        )
    except SchemaNotInitializedError as exc:
        typer.echo(f"Database error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        engine.dispose()

    typer.echo(
        f"Seeded {summary['themes_seeded']} themes, tagged {summary['complaints_tagged']} "
        f"complaints ({summary['links_upserted']} links, {summary['llm_tagged']} via LLM)."
    )


if __name__ == "__main__":
    app()
