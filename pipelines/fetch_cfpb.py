"""Download and filter public US CFPB complaints from the official CSV zip (T007)."""

import csv
import io
import tempfile
import time
import zipfile
from collections.abc import Sequence
from pathlib import Path

import requests
import typer

# Official CFPB bulk zip (metadata only since Aug 14, 2026). For complaints WITH narrative text,
# pass --zip-file pointing to a zip from CFPB's FOIA Electronic Reading Room:
# https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/
CFPB_ZIP_URL = "https://files.consumerfinance.gov/ccdb/complaints.csv.zip"
DEFAULT_PRODUCTS = (
    "Credit card",
    "Mortgage",
    "Checking or savings account",
)
DEFAULT_FROM_DATE = "2023-01-01"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "data" / "bronze" / "cfpb_complaints.csv"
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
USER_AGENT = "VoiceOfCustomer-StudentProject/0.1 (public CFPB research)"

CSV_HEADERS = [
    "Complaint ID",
    "Date received",
    "Product",
    "Sub-product",
    "Issue",
    "Sub-issue",
    "Consumer complaint narrative",
    "Company",
    "State",
    "ZIP code",
    "Submitted via",
    "Company response to consumer",
    "Timely response?",
]

app = typer.Typer(add_completion=False, help="Fetch public US CFPB complaints CSV.")


def download_cfpb_zip(
    dest_path: Path,
    url: str = CFPB_ZIP_URL,
    timeout: int = 120,
    retries: int = 3,
    backoff_seconds: float = 2.0,
    session: requests.Session | None = None,
) -> Path:
    """Stream the official CFPB complaints.csv.zip file straight to disk."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    client = session if session is not None else requests.Session()
    headers = {"User-Agent": USER_AGENT}
    last_error = "unknown error"

    for attempt in range(1, retries + 1):
        try:
            with client.get(url, headers=headers, stream=True, timeout=timeout) as response:
                if response.status_code in RETRYABLE_STATUSES:
                    last_error = f"HTTP {response.status_code}"
                    if attempt < retries and backoff_seconds > 0:
                        time.sleep(backoff_seconds * attempt)
                    continue
                response.raise_for_status()
                with dest_path.open("wb") as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            handle.write(chunk)
                return dest_path
        except requests.RequestException as exc:
            last_error = str(exc)
            if attempt < retries and backoff_seconds > 0:
                time.sleep(backoff_seconds * attempt)

    raise RuntimeError(f"Failed to download CFPB zip after {retries} attempts ({last_error}).")


def extract_filtered_csv(
    zip_path: Path,
    output_csv: Path,
    products: Sequence[str] = DEFAULT_PRODUCTS,
    from_date: str = DEFAULT_FROM_DATE,
    total_limit: int | None = None,
    balanced: bool = False,
    require_narrative: bool = False,
) -> dict[str, int | str]:
    """Stream rows directly out of the zip without unzipping the whole file to disk."""
    product_list = [p.strip() for p in products if p.strip()]
    allowed = set(product_list)

    # Set per-product caps when building a balanced sample like complaints_1k.csv.
    caps: dict[str, int] | None = None
    counts = {product: 0 for product in product_list}
    if balanced and total_limit is not None:
        base, extra = divmod(total_limit, len(product_list))
        caps = {
            product: base + (1 if index < extra else 0)
            for index, product in enumerate(product_list)
        }

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    written = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        csv_members = [name for name in zf.namelist() if name.lower().endswith(".csv")]
        if not csv_members:
            raise ValueError(f"No CSV file found inside {zip_path}")

        with (
            zf.open(csv_members[0], "r") as raw_stream,
            io.TextIOWrapper(raw_stream, encoding="utf-8", errors="replace", newline="") as text_in,
            output_csv.open("w", encoding="utf-8", newline="") as text_out,
        ):
            reader = csv.DictReader(text_in)
            writer = csv.DictWriter(text_out, fieldnames=CSV_HEADERS)
            writer.writeheader()

            for row in reader:
                product = (row.get("Product") or "").strip()
                if product not in allowed:
                    continue
                if caps is not None and counts[product] >= caps[product]:
                    continue
                received = (row.get("Date received") or "").strip()
                if not received or received < from_date:
                    continue
                narrative = (row.get("Consumer complaint narrative") or "").strip()
                if require_narrative and not narrative:
                    continue

                writer.writerow({col: (row.get(col) or "").strip() for col in CSV_HEADERS})
                counts[product] += 1
                written += 1

                if total_limit is not None and written >= total_limit:
                    break

    return {
        "rows": written,
        "bytes": output_csv.stat().st_size,
        "output_path": str(output_csv),
        **{f"product_{i}": c for i, c in enumerate(counts.values())},
    }


@app.command()
def main(
    output: Path = typer.Option(DEFAULT_OUTPUT_PATH, help="Where to save the filtered CSV."),  # noqa: B008
    zip_file: Path | None = typer.Option(  # noqa: B008
        None, help="Optional already-downloaded complaints.csv.zip (skips downloading)."
    ),
    products: str = typer.Option(
        ",".join(DEFAULT_PRODUCTS),
        help="Comma-separated CFPB product names.",
    ),
    from_date: str = typer.Option(
        DEFAULT_FROM_DATE,
        help="Earliest date received (YYYY-MM-DD).",
    ),
    limit: int | None = typer.Option(None, help="Optional maximum number of rows."),
    balanced_sample: bool = typer.Option(
        False, help="Keep an equal share of rows for each product."
    ),
    require_narrative: bool = typer.Option(
        False, help="Keep only rows that include a consumer narrative."
    ),
) -> None:
    """Download/open CFPB complaints.csv.zip and write a filtered CSV."""
    product_list = [p.strip() for p in products.split(",") if p.strip()]
    if zip_file is not None:
        result = extract_filtered_csv(
            zip_path=zip_file,
            output_csv=output,
            products=product_list,
            from_date=from_date,
            total_limit=limit,
            balanced=balanced_sample,
            require_narrative=require_narrative,
        )
    else:
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_zip = Path(tmpdir) / "complaints.csv.zip"
            download_cfpb_zip(temp_zip)
            result = extract_filtered_csv(
                zip_path=temp_zip,
                output_csv=output,
                products=product_list,
                from_date=from_date,
                total_limit=limit,
                balanced=balanced_sample,
                require_narrative=require_narrative,
            )
    typer.echo(
        f"Saved {result['rows']} rows ({result['bytes']} bytes) to {result['output_path']}"
    )


if __name__ == "__main__":
    app()
