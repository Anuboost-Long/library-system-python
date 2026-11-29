import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from services.report_service import ReportService
# Keep expected failures in this operation recoverable.
except ModuleNotFoundError:
    ReportService = None


@unittest.skipIf(ReportService is None, "Install requirements.txt to run report tests")
class ReportServiceTests(unittest.TestCase):
    """Represent report service tests."""
    def test_missing_analytics_packages_show_a_clear_error(self):
        """Verify missing analytics packages show a clear error."""
        with patch("services.report_service.pd", None), patch(
            "services.report_service.plt", None
        ):
            with self.assertRaisesRegex(ValueError, "requires pandas and matplotlib"):
                ReportService().create_summary()

    def test_pandas_counts_and_chart_are_created(self):
        """Verify pandas counts and chart are created."""
        directory = Path(tempfile.mkdtemp())
        reports = directory / "reports"
        self.write_csv(
            directory / "items.csv",
            ["item_id", "name", "item_type", "author", "is_available"],
            [
                ["BK001", "Book One", "Book", "Author", "true"],
                ["DV001", "Film One", "DVD", "Director", "true"],
            ],
        )
        self.write_csv(
            directory / "loans.csv",
            ["loan_id", "member_id", "item_id", "borrow_date", "due_date", "return_date"],
            [
                ["LN001", "Tor001", "BK001", "01/01/2026 10:00", "08/01/2026 10:00", ""],
                ["LN002", "Tor001", "BK001", "10/01/2026 10:00", "17/01/2026 10:00", "15/01/2026 10:00"],
                ["LN003", "Tor002", "DV001", "01/02/2026 10:00", "08/02/2026 10:00", ""],
            ],
        )

        summary, chart_path = ReportService(directory, reports).create_summary()

        self.assertEqual(summary["Loans per category"].to_dict(), {"Book": 2, "DVD": 1})
        self.assertEqual(summary["Loan status"].to_dict(), {"Active": 2, "Returned": 1})
        self.assertTrue(chart_path.is_file())

    def write_csv(self, path, headers, rows):
        """Handle write csv."""
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            writer.writerows(rows)
