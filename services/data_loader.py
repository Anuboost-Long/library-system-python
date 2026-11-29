"""Load the library's initial state from its CSV data files."""

import csv
from datetime import datetime
from pathlib import Path

from models.library_item import LibraryItem
from models.library_member import LibraryMember, NormalMember, PremiumMember
from models.loan import Loan
from services.library.library_service import LibraryService
from services.loan.loan_service import LoanService
from services.member.member_service import MemberService


DATA_DIRECTORY = Path(__file__).resolve().parents[1] / "data"
MEMBER_TYPES: dict[str, type[LibraryMember]] = {
    "Normal": NormalMember,
    "Premium": PremiumMember,
}
DATE_TIME_FORMAT = "%d/%m/%Y %H:%M"
REQUIRED_HEADERS = {
    "items.csv": {"item_id", "name", "item_type", "author", "is_available"},
    "members.csv": {
        "membership_type",
        "name",
        "dob",
        "email",
        "phone",
        "member_id",
        "registered_at",
    },
    "loans.csv": {
        "loan_id",
        "member_id",
        "item_id",
        "borrow_date",
        "due_date",
        "return_date",
    },
}


class DataLoadError(ValueError):
    """Describe a CSV problem without exposing a startup traceback."""


def load_data(
    library_service: LibraryService,
    member_service: MemberService,
    loan_service: LoanService,
) -> None:
    """Load data."""
    items = load_items()
    members = load_members()
    loans = load_loans()
    # Validate relationships before services mutate their in-memory state, so
    # startup either loads a complete, consistent library or reports the row.
    validate_loan_references(members, items, loans)
    validate_item_availability(items, loans)

    try:
        library_service.add_items(items)
        member_service.register_members(members)
        loan_service.add_loans(loans)
    # Keep expected failures in this operation recoverable.
    except ValueError as error:
        raise DataLoadError(f"Invalid CSV data: {error}") from error
def load_items() -> list[LibraryItem]:
    """Load items."""
    items = []

    for row_number, row in read_rows("items.csv"):
        try:
            require_fields(row, "item_id", "name", "item_type", "is_available")
            items.append(
                LibraryItem(
                    item_id=row["item_id"],
                    name=row["name"],
                    item_type=row["item_type"],
                    author=row["author"] or None,
                    is_available=parse_boolean(row["is_available"]),
                )
            )
        # Keep expected failures in this operation recoverable.
        except (KeyError, ValueError) as error:
            raise invalid_row("items.csv", row_number, error) from error

    return items


def load_members() -> list[LibraryMember]:
    """Load members."""
    members = []

    for row_number, row in read_rows("members.csv"):
        try:
            require_fields(
                row,
                "membership_type",
                "name",
                "dob",
                "email",
                "phone",
                "member_id",
                "registered_at",
            )
            member_type = MEMBER_TYPES.get(row["membership_type"])

            if member_type is None:
                raise ValueError("Membership type must be Normal or Premium")

            members.append(
                member_type(
                    name=row["name"],
                    dob=row["dob"],
                    email=row["email"],
                    phone=row["phone"],
                    member_id=row["member_id"],
                    registered_at=row["registered_at"],
                )
            )
        # Keep expected failures in this operation recoverable.
        except (KeyError, ValueError) as error:
            raise invalid_row("members.csv", row_number, error) from error

    return members


def load_loans() -> list[Loan]:
    """Load loans."""
    loans = []

    for row_number, row in read_rows("loans.csv"):
        try:
            require_fields(
                row, "loan_id", "member_id", "item_id", "borrow_date", "due_date"
            )
            loans.append(
                Loan(
                    loan_id=row["loan_id"],
                    member_id=row["member_id"],
                    item_id=row["item_id"],
                    borrow_date=parse_datetime(row["borrow_date"]),
                    due_date=parse_datetime(row["due_date"]),
                    return_date=(
                        parse_datetime(row["return_date"])
                        if row["return_date"]
                        else None
                    ),
                )
            )
        # Keep expected failures in this operation recoverable.
        except (KeyError, ValueError) as error:
            raise invalid_row("loans.csv", row_number, error) from error

    return loans


def read_rows(filename: str) -> list[tuple[int, dict[str, str]]]:
    """Handle read rows."""
    path = DATA_DIRECTORY / filename

    try:
        with path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            # Validate CSV structure before processing rows so a missing column
            # is reported clearly instead of becoming a later KeyError.
            actual_headers = set(reader.fieldnames or [])
            missing_headers = REQUIRED_HEADERS[filename] - actual_headers

            if missing_headers:
                missing = ", ".join(sorted(missing_headers))
                raise DataLoadError(f"{filename} is missing required column(s): {missing}")

            return list(enumerate(reader, start=2))
    # Keep expected failures in this operation recoverable.
    except FileNotFoundError as error:
        raise DataLoadError(f"Required data file is missing: {filename}") from error
    # Keep expected failures in this operation recoverable.
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise DataLoadError(f"Could not read {filename}: {error}") from error


def invalid_row(filename: str, row_number: int, error: Exception) -> DataLoadError:
    """Handle invalid row."""
    return DataLoadError(f"Invalid {filename} row {row_number}: {error}")


def require_fields(row: dict[str, str], *field_names: str) -> None:
    """Handle require fields."""
    for field_name in field_names:
        value = row[field_name]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} cannot be empty")


def validate_item_availability(items: list[LibraryItem], loans: list[Loan]) -> None:
    """Validate item availability."""
    active_item_ids = {loan.item_id for loan in loans if loan.return_date is None}

    for item in items:
        # Availability is stored for quick display, but active loan history is
        # authoritative; the two values must agree when data is loaded.
        should_be_available = item.item_id not in active_item_ids
        if item.is_available != should_be_available:
            expected = "available" if should_be_available else "borrowed"
            raise DataLoadError(
                f"Invalid items.csv: item {item.item_id} should be marked {expected} "
                "to match loans.csv"
            )


def validate_loan_references(
    members: list[LibraryMember], items: list[LibraryItem], loans: list[Loan]
) -> None:
    """Validate loan references."""
    member_ids = {member.member_id for member in members}
    item_ids = {item.item_id for item in items}

    for row_number, loan in enumerate(loans, start=2):
        if loan.member_id not in member_ids:
            raise DataLoadError(
                f"Invalid loans.csv row {row_number}: member {loan.member_id} does not exist"
            )

        if loan.item_id not in item_ids:
            raise DataLoadError(
                f"Invalid loans.csv row {row_number}: item {loan.item_id} does not exist"
            )


def parse_boolean(value: str) -> bool:
    """Handle parse boolean."""
    if value == "true":
        return True

    if value == "false":
        return False

    raise ValueError("Availability must be true or false")


def parse_datetime(value: str) -> datetime:
    """Handle parse datetime."""
    return datetime.strptime(value, DATE_TIME_FORMAT)
