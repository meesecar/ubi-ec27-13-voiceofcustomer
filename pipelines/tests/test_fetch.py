"""Offline tests for the CFPB CSV zip downloader and filter (T006)."""

import io
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

PRODUCTS = [
    "Credit card",
    "Mortgage",
    "Checking or savings account",
]

HEADERS = (
    "Date received,Product,Sub-product,Issue,Sub-issue,Consumer complaint narrative,"
    "Company public response,Company,State,ZIP code,Tags,Consumer consent provided?,"
    "Submitted via,Date sent to company,Company response to consumer,Timely response?,"
    "Consumer disputed?,Complaint ID\n"
)


def _make_sample_zip_bytes(csv_rows: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("complaints.csv", HEADERS + csv_rows)
    return buf.getvalue()


def _make_fake_stream_response(data: bytes, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.raise_for_status.return_value = None
    resp.iter_content.return_value = [data]
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


def test_filter_zip_keeps_products_date_window_and_zip_zeros(tmp_path: Path) -> None:
    """Filtering a CFPB zip keeps only target products, dates >= from_date, and ZIP zeros."""
    from fetch_cfpb import extract_filtered_csv

    rows = (
        "2024-05-01,Credit card,General,Unexpected fee,,Charged a fee,,Acme Bank,MA,01923,,,"
        "Web,2024-05-01,Closed with explanation,Yes,,9001\n"
        "2022-01-01,Credit card,General,Old row,,Too old,,Acme Bank,CA,94105,,,"
        "Web,2022-01-01,Closed with explanation,Yes,,9002\n"
        "2024-06-01,Debt collection,Other,Debt issue,,Wrong product,,Col LLC,NY,10001,,,"
        "Web,2024-06-01,Closed,Yes,,9003\n"
        "2024-07-01,Mortgage,Conventional,Escrow,,Escrow jump,,Home Co,TX,73301,,,"
        "Web,2024-07-01,Closed with explanation,Yes,,9004\n"
        "2024-08-01,Checking or savings account,Checking,Hold,,Long hold,,Bank X,FL,33101,,,"
        "Web,2024-08-01,Closed with explanation,No,,9005\n"
    )
    zip_path = tmp_path / "complaints.csv.zip"
    zip_path.write_bytes(_make_sample_zip_bytes(rows))
    out_csv = tmp_path / "bronze" / "cfpb_complaints.csv"

    stats = extract_filtered_csv(
        zip_path=zip_path,
        output_csv=out_csv,
        products=PRODUCTS,
        from_date="2023-01-01",
    )

    assert stats["rows"] == 3
    df = pd.read_csv(out_csv, dtype=str)
    assert list(df["Complaint ID"]) == ["9001", "9004", "9005"]
    assert df.loc[0, "ZIP code"] == "01923"


def test_extract_balanced_sample_prefers_rows_with_narratives(tmp_path: Path) -> None:
    """Balanced sample grabs an equal share per product with real narratives."""
    from fetch_cfpb import extract_filtered_csv

    rows = (
        "2024-01-01,Credit card,,Fee,,,,Bank,CA,90001,,,Web,2024-01-01,Closed,Yes,,1\n"
        "2024-01-02,Credit card,,Fee,,Real story 1,,Bank,CA,90001,,,Web,2024-01-02,Closed,Yes,,2\n"
        "2024-01-03,Mortgage,,Escrow,,Real story 2,,Bank,NY,10001,,,Web,2024-01-03,Closed,Yes,,3\n"
        "2024-01-04,Checking or savings account,,Hold,,Real story 3,,Bank,TX,73301,,,Web,"
        "2024-01-04,Closed,Yes,,4\n"
    )
    zip_path = tmp_path / "complaints.csv.zip"
    zip_path.write_bytes(_make_sample_zip_bytes(rows))
    out_csv = tmp_path / "sample" / "complaints_1k.csv"

    stats = extract_filtered_csv(
        zip_path=zip_path,
        output_csv=out_csv,
        products=PRODUCTS,
        from_date="2023-01-01",
        total_limit=3,
        balanced=True,
        require_narrative=True,
    )

    assert stats["rows"] == 3
    df = pd.read_csv(out_csv, dtype=str)
    assert list(df["Complaint ID"]) == ["2", "3", "4"]
    assert all(df["Consumer complaint narrative"].str.startswith("Real story"))


def test_download_zip_retries_transient_error(tmp_path: Path) -> None:
    """Retries once on HTTP 503 and writes the downloaded zip bytes."""
    from fetch_cfpb import download_cfpb_zip

    payload = _make_sample_zip_bytes("")
    fake_session = MagicMock()
    fake_session.get.side_effect = [
        _make_fake_stream_response(b"", status_code=503),
        _make_fake_stream_response(payload, status_code=200),
    ]

    dest = tmp_path / "complaints.csv.zip"
    download_cfpb_zip(
        dest_path=dest,
        retries=2,
        backoff_seconds=0.0,
        session=fake_session,
    )

    assert fake_session.get.call_count == 2
    assert dest.read_bytes() == payload


def test_download_zip_raises_clear_error_after_retries(tmp_path: Path) -> None:
    """Raises a readable RuntimeError when CFPB stays unavailable."""
    from fetch_cfpb import download_cfpb_zip

    fake_session = MagicMock()
    fake_session.get.return_value = _make_fake_stream_response(b"", status_code=500)

    with pytest.raises(RuntimeError, match="Failed to download CFPB zip"):
        download_cfpb_zip(
            dest_path=tmp_path / "complaints.csv.zip",
            retries=2,
            backoff_seconds=0.0,
            session=fake_session,
        )
