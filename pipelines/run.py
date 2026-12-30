"""One-command medallion pipeline CLI: bronze -> silver -> gold -> checks -> Postgres (T009)."""

import shutil
from pathlib import Path

import typer
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine

from bronze_to_silver import clean_bronze_to_silver
from fetch_cfpb import DEFAULT_FROM_DATE, DEFAULT_PRODUCTS, download_cfpb_zip, extract_filtered_csv
from load_postgres import (
    SchemaNotInitializedError,
    ensure_schema_ready,
    save_quality_checks,
    upsert_complaints,
)
from quality import all_checks_passed, run_quality_checks
from silver_to_gold import build_gold_summaries
from storage import DEFAULT_DATA_DIR, MedallionPaths

app = typer.Typer(add_completion=False, help="Run the VoiceOfCustomer complaint pipeline.")


class PipelineSettings(BaseSettings):
    """Environment-driven settings for the pipeline (never hard-code DB secrets)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: SecretStr | None = None
    CFPB_PRODUCTS: str = ",".join(DEFAULT_PRODUCTS)
    CFPB_FROM_DATE: str = DEFAULT_FROM_DATE


def _stage_bronze_input(
    source: str,
    paths: MedallionPaths,
    input_file: Path | None,
    zip_file: Path | None,
    products: list[str],
    from_date: str,
    limit: int | None,
) -> Path:
    """Place the chosen input CSV into bronze/ (or fail clearly if invalid)."""
    paths.ensure_dirs()
    if source == "sample":
        if not paths.sample_file.exists():
            raise FileNotFoundError(f"Sample CSV missing: {paths.sample_file}")
        shutil.copy2(paths.sample_file, paths.bronze_file)
        return paths.bronze_file

    if source == "file":
        if input_file is None or not input_file.exists():
            raise FileNotFoundError(f"Input file not found: {input_file}")
        shutil.copy2(input_file, paths.bronze_file)
        return paths.bronze_file

    if source == "cfpb":
        if zip_file is not None:
            extract_filtered_csv(
                zip_path=zip_file,
                output_csv=paths.bronze_file,
                products=products,
                from_date=from_date,
                total_limit=limit,
            )
            return paths.bronze_file
        temp_zip = paths.bronze_dir / "download.zip"
        try:
            download_cfpb_zip(temp_zip)
            extract_filtered_csv(
                zip_path=temp_zip,
                output_csv=paths.bronze_file,
                products=products,
                from_date=from_date,
                total_limit=limit,
            )
        finally:
            if temp_zip.exists():
                temp_zip.unlink()
        return paths.bronze_file

    raise ValueError(f"Unknown --source '{source}'. Choose from: sample, file, cfpb.")


@app.command()
def main(
    source: str = typer.Option("sample", help="Input source: sample, file, or cfpb."),
    input_file: Path | None = typer.Option(  # noqa: B008
        None, "--input", help="Local CSV path when --source file."
    ),
    zip_file: Path | None = typer.Option(  # noqa: B008
        None, "--zip-file", help="Optional local CFPB zip when --source cfpb."
    ),
    products: str | None = typer.Option(None, help="Comma-separated product allowlist."),
    from_date: str | None = typer.Option(None, help="Earliest date received (YYYY-MM-DD)."),
    limit: int | None = typer.Option(None, help="Optional max rows when --source cfpb."),
    data_dir: Path = typer.Option(DEFAULT_DATA_DIR, help="Root data directory."),  # noqa: B008
    database_url: str | None = typer.Option(
        None, "--database-url", help="Optional DB URL override (defaults to DATABASE_URL env)."
    ),
    skip_db: bool = typer.Option(False, help="Skip saving quality_checks and complaints."),
) -> None:
    """Run bronze -> silver -> gold -> 5 quality checks -> safe PostgreSQL load."""
    settings = PipelineSettings()
    product_csv = products if products is not None else settings.CFPB_PRODUCTS
    product_list = [p.strip() for p in product_csv.split(",") if p.strip()]
    start_date = from_date if from_date is not None else settings.CFPB_FROM_DATE
    paths = MedallionPaths(data_dir)

    try:
        bronze_csv = _stage_bronze_input(
            source=source,
            paths=paths,
            input_file=input_file,
            zip_file=zip_file,
            products=product_list,
            from_date=start_date,
            limit=limit,
        )
        silver_df, stats = clean_bronze_to_silver(
            input_csv=bronze_csv,
            output_parquet=paths.silver_file,
            allowed_products=product_list,
        )
        monthly_df, theme_df = build_gold_summaries(
            silver_df=silver_df,
            monthly_trends_path=paths.monthly_trends_file,
            theme_summary_path=paths.theme_summary_file,
        )
        run_id, checks = run_quality_checks(
            silver_df=silver_df,
            allowed_products=product_list,
            stats=stats,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        typer.echo(f"Pipeline error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(
        f"Run {run_id}: silver={len(silver_df)} rows, "
        f"gold_monthly={len(monthly_df)} buckets, gold_theme={len(theme_df)} buckets"
    )
    for item in checks:
        mark = "PASS" if item.passed else "FAIL"
        typer.echo(f"  [{mark}] {item.check_name} (metric={item.metric_value})")

    if skip_db:
        if not all_checks_passed(checks):
            typer.echo("Quality gate FAILED (skip-db mode).", err=True)
            raise typer.Exit(code=1)
        return

    resolved_url = database_url or (
        settings.DATABASE_URL.get_secret_value() if settings.DATABASE_URL is not None else None
    )
    if not resolved_url:
        typer.echo("DATABASE_URL is required unless --skip-db is passed.", err=True)
        raise typer.Exit(code=1)

    engine = create_engine(resolved_url, pool_pre_ping=True)
    try:
        ensure_schema_ready(engine)
        save_quality_checks(engine, checks)

        # Strict gate (Q2-A): save checks first, then stop before touching complaints.
        if not all_checks_passed(checks):
            failed = [c.check_name for c in checks if not c.passed]
            typer.echo(
                f"Quality gate FAILED ({', '.join(failed)}). Skipped loading complaints.",
                err=True,
            )
            raise typer.Exit(code=1)

        loaded = upsert_complaints(engine, silver_df)
        typer.echo(f"Upserted {loaded} complaints safely (0 duplicates).")
    except SchemaNotInitializedError as exc:
        typer.echo(f"Database error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        engine.dispose()


if __name__ == "__main__":
    app()
