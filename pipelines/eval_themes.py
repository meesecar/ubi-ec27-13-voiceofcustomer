"""Score keyword theme predictions against the 50 human-labeled stories (AC-02) (T005)."""

from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
import typer

from theme_tagger import VALID_THEME_NAMES, classify_complaint

DEFAULT_LABELS_CSV = Path(__file__).resolve().parent.parent / "docs" / "theme_labels_50.csv"
DEFAULT_THRESHOLD = 0.75

app = typer.Typer(add_completion=False, help="Evaluate theme tagger agreement (AC-02).")


def evaluate_labels_csv(
    labels_csv: Path,
    threshold: float = DEFAULT_THRESHOLD,
) -> dict[str, Any]:
    """Compare top-1 keyword predictions against human labels and return a report."""
    if not labels_csv.exists():
        raise FileNotFoundError(f"Labels file not found: {labels_csv}")

    df = pd.read_csv(labels_csv, dtype=str, keep_default_na=False)
    required = {"complaint_id", "issue", "sub_issue", "narrative", "human_theme"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Labels CSV missing required columns: {missing}")

    correct = 0
    per_theme_total: Counter[str] = Counter()
    per_theme_correct: Counter[str] = Counter()
    mismatches: list[dict[str, Any]] = []

    for row in df.to_dict(orient="records"):
        human = str(row["human_theme"]).strip()
        if human not in VALID_THEME_NAMES:
            raise ValueError(
                f"Unknown human_theme '{human}' for complaint {row['complaint_id']}. "
                f"Allowed: {sorted(VALID_THEME_NAMES)}"
            )

        matches = classify_complaint(row["issue"], row["sub_issue"], row["narrative"])
        predicted = matches[0].theme

        per_theme_total[human] += 1
        if predicted == human:
            correct += 1
            per_theme_correct[human] += 1
        else:
            mismatches.append(
                {
                    "complaint_id": row["complaint_id"],
                    "issue": row["issue"],
                    "human_theme": human,
                    "predicted_theme": predicted,
                    "confidence": matches[0].confidence,
                }
            )

    total = len(df)
    agreement = (correct / total) if total else 0.0
    per_theme = {
        name: {
            "correct": per_theme_correct[name],
            "total": per_theme_total[name],
        }
        for name in sorted(per_theme_total)
    }

    return {
        "total": total,
        "correct": correct,
        "agreement": agreement,
        "threshold": threshold,
        "passed": total > 0 and agreement >= threshold,
        "per_theme": per_theme,
        "mismatches": mismatches,
    }


@app.command()
def main(
    labels_csv: Path = typer.Option(DEFAULT_LABELS_CSV, help="Path to theme_labels_50.csv."),  # noqa: B008
    threshold: float = typer.Option(DEFAULT_THRESHOLD, help="Minimum agreement (default 0.75)."),
) -> None:
    """Run offline AC-02 agreement evaluation and print mismatches clearly."""
    report = evaluate_labels_csv(labels_csv=labels_csv, threshold=threshold)
    pct = report["agreement"] * 100.0
    status = "PASS" if report["passed"] else "FAIL"
    typer.echo(
        f"[{status}] Theme agreement: {report['correct']}/{report['total']} "
        f"({pct:.1f}%, target >= {threshold * 100:.0f}%)"
    )
    typer.echo("Per theme:")
    for name, counts in report["per_theme"].items():
        typer.echo(f"  - {name}: {counts['correct']}/{counts['total']}")
    if report["mismatches"]:
        typer.echo(f"Mismatches ({len(report['mismatches'])}):")
        for item in report["mismatches"]:
            typer.echo(
                f"  * {item['complaint_id']}: human={item['human_theme']} "
                f"vs predicted={item['predicted_theme']} (issue={item['issue']})"
            )
    if not report["passed"]:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
