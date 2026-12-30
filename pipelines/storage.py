"""Simple path helper for the bronze, silver, gold, and sample data folders (T003)."""

from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"


@dataclass(frozen=True)
class MedallionPaths:
    """Keeps all pipeline folder and file locations in one place."""

    root: Path = DEFAULT_DATA_DIR

    @property
    def bronze_dir(self) -> Path:
        return self.root / "bronze"

    @property
    def silver_dir(self) -> Path:
        return self.root / "silver"

    @property
    def gold_dir(self) -> Path:
        return self.root / "gold"

    @property
    def sample_dir(self) -> Path:
        return self.root / "sample"

    @property
    def sample_file(self) -> Path:
        return self.sample_dir / "complaints_1k.csv"

    @property
    def bronze_file(self) -> Path:
        return self.bronze_dir / "cfpb_complaints.csv"

    @property
    def silver_file(self) -> Path:
        return self.silver_dir / "complaints.parquet"

    @property
    def monthly_trends_file(self) -> Path:
        return self.gold_dir / "monthly_issue_trends.parquet"

    @property
    def theme_summary_file(self) -> Path:
        return self.gold_dir / "theme_summary.parquet"

    def ensure_dirs(self) -> None:
        """Create bronze, silver, gold, and sample folders if they do not exist."""
        for folder in (self.bronze_dir, self.silver_dir, self.gold_dir, self.sample_dir):
            folder.mkdir(parents=True, exist_ok=True)
