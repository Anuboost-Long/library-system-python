"""Save library data to the CSV files used by the application."""

import csv
from pathlib import Path

from models.library_item import LibraryItem
from models.library_member import LibraryMember
from models.loan import Loan


DATE_FORMAT = "%d/%m/%Y"
DATE_TIME_FORMAT = "%d/%m/%Y %H:%M"
DATA_DIRECTORY = Path(__file__).resolve().parents[1] / "data"
FILE_HEADERS = {
    "members.csv": [
        "membership_type",
        "name",
        "dob",
        "email",
        "phone",
        "member_id",
        "registered_at",
    ],
    "items.csv": ["item_id", "name", "item_type", "author", "is_available"],
    "loans.csv": [
        "loan_id",
        "member_id",
        "item_id",
        "borrow_date",
        "due_date",
        "return_date",
    ],
}


class CsvRepository:
    """Represent csv repository."""
    def __init__(self, data_directory: Path = DATA_DIRECTORY) -> None:
        """Initialize this object."""
        self.data_directory = data_directory

    def save_members(self, members: list[LibraryMember]) -> None:
        """Save members."""
        self.write_rows(
            "members.csv",
            [
                {
                    "membership_type": member.membership_name,
                    "name": member.name,
                    "dob": member.dob.strftime(DATE_FORMAT),
                    "email": member.email,
                    "phone": member.phone,
                    "member_id": member.member_id,
                    "registered_at": member.registered_at.strftime(DATE_FORMAT),
                }
                for member in members
            ],
        )

    def save_items(self, items: list[LibraryItem]) -> None:
        """Save items."""
        self.write_rows(
            "items.csv",
            [
                {
                    "item_id": item.item_id,
                    "name": item.name,
                    "item_type": item.item_type,
                    "author": item.author or "",
                    "is_available": str(item.is_available).lower(),
                }
                for item in items
            ],
        )

    def save_loans(self, loans: list[Loan]) -> None:
        """Save loans."""
        self.write_rows(
            "loans.csv",
            [
                {
                    "loan_id": loan.loan_id,
                    "member_id": loan.member_id,
                    "item_id": loan.item_id,
                    "borrow_date": loan.borrow_date.strftime(DATE_TIME_FORMAT),
                    "due_date": loan.due_date.strftime(DATE_TIME_FORMAT),
                    "return_date": (
                        loan.return_date.strftime(DATE_TIME_FORMAT)
                        if loan.return_date is not None
                        else ""
                    ),
                }
                for loan in loans
            ],
        )

    def save_loan_state(self, loans: list[Loan], items: list[LibraryItem]) -> None:
        # Loans and item availability change together when borrowing/returning,
        # so callers use one operation to persist the matching pair of files.
        """Save loan state."""
        self.save_loans(loans)
        self.save_items(items)

    def write_rows(self, filename: str, rows: list[dict[str, str]]) -> None:
        """Handle write rows."""
        try:
            with (self.data_directory / filename).open(
                "w", newline="", encoding="utf-8"
            ) as file:
                writer = csv.DictWriter(file, fieldnames=FILE_HEADERS[filename])
                writer.writeheader()
                writer.writerows(rows)
        # Keep expected failures in this operation recoverable.
        except (OSError, csv.Error) as error:
            raise OSError(f"Could not save {filename}: {error}") from error
