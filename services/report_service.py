"""CSV analytics and chart creation for the console application."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_DIRECTORY = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_DIRECTORY / ".matplotlib"))

from services.csv_repository import DATA_DIRECTORY

try:
    import matplotlib
    import pandas as pd

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
# Keep expected failures in this operation recoverable.
except ImportError:
    matplotlib = None
    pd = None
    plt = None


REPORT_DIRECTORY = PROJECT_DIRECTORY / "reports"


class ReportService:
    """Build CSV summaries and an optional most-borrowed chart."""

    def __init__(
        self,
        data_directory: Path = DATA_DIRECTORY,
        report_directory: Path = REPORT_DIRECTORY,
    ) -> None:
        """Initialize this object."""
        self.data_directory = data_directory
        self.report_directory = report_directory

    def create_summary(self) -> tuple[dict[str, pd.Series], Path | None]:
        """Create grouped loan reports from the saved CSV files."""
        if pd is None or plt is None:
            raise ValueError(
                "CSV analytics requires pandas and matplotlib. Install requirements.txt."
            )

        loans = self.read_csv("loans.csv")
        items = self.read_csv("items.csv")

        # A joined report has no meaningful categories or chart until both
        # source files contain records.
        if loans.empty or items.empty:
            return {}, None

        # Join names and categories onto loan rows because loans retain IDs,
        # while item details remain owned by items.csv.
        loans_with_items = loans.merge(
            items[["item_id", "name", "item_type"]], on="item_id", how="left"
        )
        category_counts = loans_with_items.groupby("item_type").size().sort_values(
            ascending=False
        )
        member_counts = loans.groupby("member_id").size().sort_values(ascending=False)
        item_counts = loans_with_items.groupby(["item_id", "name"]).size().sort_values(
            ascending=False
        )
        status_counts = loans["return_date"].fillna("").eq("").map(
            {True: "Active", False: "Returned"}
        ).value_counts()
        chart_path = self.create_most_borrowed_chart(item_counts)

        return {
            "Loans per category": category_counts,
            "Loans per member": member_counts,
            "Most borrowed items": item_counts,
            "Loan status": status_counts,
        }, chart_path

    def read_csv(self, filename: str) -> pd.DataFrame:
        """Read one report source file with consistent CSV settings."""
        path = self.data_directory / filename
        try:
            return pd.read_csv(path, dtype=str, keep_default_na=False)
        # Keep expected failures in this operation recoverable.
        except (FileNotFoundError, OSError, pd.errors.ParserError) as error:
            raise ValueError(f"Could not create reports from {filename}: {error}") from error

    def create_most_borrowed_chart(self, item_counts: pd.Series) -> Path | None:
        """Save a bar chart when borrowed-item data is available."""
        if item_counts.empty:
            return None

        labels = [f"{item_id}: {name}" for item_id, name in item_counts.index]
        self.report_directory.mkdir(parents=True, exist_ok=True)
        chart_path = self.report_directory / "most_borrowed.png"
        figure, axis = plt.subplots(figsize=(10, 5))
        axis.bar(labels, item_counts.values, color="#287d70")
        axis.set_title("Most Borrowed Library Items")
        axis.set_xlabel("Item")
        axis.set_ylabel("Loans")
        axis.tick_params(axis="x", labelrotation=35)
        figure.tight_layout()
        figure.savefig(chart_path, dpi=150)
        plt.close(figure)
        return chart_path
