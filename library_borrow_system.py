"""Standalone Library Borrow System. Run tests with: python library_borrow_system.py --test."""
import csv
import os
import re
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

PROJECT_DIRECTORY = Path(__file__).resolve().parent
DATA_DIRECTORY = PROJECT_DIRECTORY / "data"
REPORT_DIRECTORY = PROJECT_DIRECTORY / "reports"
DATE_FORMAT = "%d/%m/%Y"
DATE_TIME_FORMAT = "%d/%m/%Y %H:%M"
GREEN = "\033[92m"
BLUE = "\033[94m"
RED = "\033[91m"
RESET = "\033[0m"
FILE_HEADERS = {
    "members.csv": ["membership_type", "name", "dob", "email", "phone", "member_id", "registered_at"],
    "items.csv": ["item_id", "name", "item_type", "author", "is_available"],
    "loans.csv": ["loan_id", "member_id", "item_id", "borrow_date", "due_date", "return_date"],
}


def check_date_validity(value: str, max_date: date | None = None) -> bool:
    """Return whether a date uses the required format and upper bound."""
    parts = value.split("/")
    # Enforce the displayed DD/MM/YYYY format before converting it; date()
    # alone would accept values such as 1/1/2026 that the UI does not accept.
    if len(parts) != 3 or tuple(map(len, parts)) != (2, 2, 4) or not all(part.isascii() and part.isdigit() for part in parts):
        return False
    try:
        parsed = date(int(parts[2]), int(parts[1]), int(parts[0]))
    except ValueError:
        return False
    return max_date is None or parsed <= max_date


def normalize_identifier(label: str, prefix: str, value: str) -> str:
    """Return one canonical identifier for a supported prefix and number."""
    if not isinstance(value, str):
        raise ValueError(f"Invalid {label}")

    match = re.fullmatch(rf"{re.escape(prefix)}-?(\d+)", value.strip())

    if match is None or int(match.group(1)) < 1:
        raise ValueError(f"Invalid {label}")

    return f"{prefix}{int(match.group(1)):03}"


class Person:
    """Store validated personal contact details."""
    def __init__(self, name: str, dob: str, email: str, phone: str):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Name cannot be empty")
        # A birth date cannot be in the future, even if its format is valid.
        if not check_date_validity(dob.strip(), date.today()):
            raise ValueError("Invalid date of birth")
        if not isinstance(email, str) or "@" not in email.strip():
            raise ValueError("Invalid email")
        if not isinstance(phone, str) or not phone.strip():
            raise ValueError("Phone cannot be empty")
        self.name, self.dob, self.email, self.phone = name.strip(), datetime.strptime(dob.strip(), DATE_FORMAT).date(), email.strip(), phone.strip()

    def describe(self) -> str:
        return f"Name: {self.name}\nDate of birth: {self.dob:{DATE_FORMAT}}\nEmail: {self.email}\nPhone: {self.phone}"


class LibraryMember(Person):
    """Represent a library member with borrowing rules."""
    def __init__(self, name: str, dob: str, email: str, phone: str, member_id: str, registered_at: str):
        super().__init__(name, dob, email, phone)
        self._member_id = normalize_identifier("Member ID", "Tor", member_id)
        # Assign through the setter so construction and future updates use the
        # same registration-date validation rule.
        self.registered_at = registered_at

    @property
    def member_id(self) -> str:
        # Member IDs identify relationships in loans, so callers can read but
        # cannot replace an ID after the member has been registered.
        return self._member_id

    @property
    def registered_at(self) -> date:
        return self._registered_at

    @registered_at.setter
    def registered_at(self, value: str) -> None:
        # A property setter protects the field both during __init__ and if a
        # later caller changes it, preventing impossible future dates in CSV.
        if not isinstance(value, str) or not check_date_validity(value, date.today()):
            raise ValueError("Invalid date")
        self._registered_at = datetime.strptime(value, DATE_FORMAT).date()

    @property
    def membership_name(self) -> str:
        raise NotImplementedError

    def loan_period(self) -> int:
        raise NotImplementedError

    def borrowing_limit(self) -> int:
        raise NotImplementedError

    def describe(self) -> dict[str, str]:
        # Returning labelled values lets list screens create tables without
        # duplicating model fields in their UI code.
        return {
            "Member ID": self.member_id,
            "Name": self.name,
            "Type": self.membership_name,
            "Email": self.email,
            "Phone": self.phone,
            "Registered": f"{self.registered_at:{DATE_FORMAT}}",
        }


class NormalMember(LibraryMember):
    """Provide the standard membership borrowing rules."""
    membership_name = property(lambda _: "Normal")
    loan_period = lambda _: 7
    borrowing_limit = lambda _: 5


class PremiumMember(LibraryMember):
    """Provide the extended membership borrowing rules."""
    membership_name = property(lambda _: "Premium")
    loan_period = lambda _: 14
    borrowing_limit = lambda _: 7


class LibraryItem:
    """Represent a catalogued item and its availability."""
    def __init__(self, item_id: str, name: str, item_type: str, author: str | None = None, is_available: bool = True):
        self._item_id = normalize_identifier("Item ID", "BK", item_id)
        self.name, self.item_type = self.required("Name", name), self.required("Item type", item_type)
        if author is not None and not isinstance(author, str):
            raise ValueError("Author must be a string")
        # CSV values are converted before this point so objects never carry
        # ambiguous strings such as "yes" or "false" as availability.
        if not isinstance(is_available, bool):
            raise ValueError("Availability must be a boolean")
        self.author, self.is_available = author.strip() if author and author.strip() else None, is_available

    @staticmethod
    def required(label: str, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} cannot be empty")
        return value.strip()

    @property
    def item_id(self) -> str:
        return self._item_id

    def describe(self, selected: bool = False) -> dict[str, str]:
        # Colour supplements the written state, so the table remains usable
        # in terminals that do not render ANSI colours.
        status = (
            f"{BLUE}Selected{RESET}"
            if selected
            else f"{GREEN}Available{RESET}"
            if self.is_available
            else f"{RED}Borrowed{RESET}"
        )
        return {
            "Item ID": self.item_id,
            "Name": self.name,
            "Type": self.item_type,
            "Author": self.author or "Not specified",
            "Status": status,
        }


class Loan:
    """Represent one member borrowing one library item."""
    def __init__(self, loan_id: str, member_id: str, item_id: str, borrow_date: datetime, due_date: datetime, return_date: datetime | None = None):
        self._loan_id = normalize_identifier("Loan ID", "LN", loan_id)
        self._member_id = normalize_identifier("Member ID", "Tor", member_id)
        self._item_id = normalize_identifier("Item ID", "BK", item_id)
        if not isinstance(borrow_date, datetime) or not isinstance(due_date, datetime):
            raise ValueError("Loan dates must be timestamps")
        if due_date < borrow_date:
            raise ValueError("Due date cannot be before the borrow date")
        self.borrow_date, self.due_date = borrow_date, due_date
        # The setter validates the optional return date during construction and
        # again when LoanService records a return.
        self.return_date = return_date

    @property
    def loan_id(self) -> str:
        # IDs are read-only because changing one would break CSV history.
        return self._loan_id

    @property
    def member_id(self) -> str:
        return self._member_id

    @property
    def item_id(self) -> str:
        return self._item_id

    @property
    def return_date(self) -> datetime | None:
        return self._return_date

    @return_date.setter
    def return_date(self, value: datetime | None) -> None:
        # Return dates are optional for active loans, but a recorded return
        # must be a timestamp that is not earlier than the borrow date.
        if value is not None and (not isinstance(value, datetime) or value < self.borrow_date):
            raise ValueError("Invalid return date")
        self._return_date = value

    def is_overdue(self) -> bool:
        return self.return_date is None and self.due_date < datetime.now()

    def describe(self) -> dict[str, str]:
        returned = self.return_date.strftime(DATE_TIME_FORMAT) if self.return_date else "Not returned"
        return {
            "Loan ID": self.loan_id,
            "Member ID": self.member_id,
            "Item ID": self.item_id,
            "Borrowed": f"{self.borrow_date:{DATE_TIME_FORMAT}}",
            "Due": f"{self.due_date:{DATE_TIME_FORMAT}}",
            "Returned": returned,
        }


class MemberService:
    """Manage the library's in-memory member collection."""
    def __init__(self):
        self.members: dict[str, LibraryMember] = {}

    def register(self, member: LibraryMember) -> None:
        self.register_members([member])

    def register_members(self, members: list[LibraryMember]) -> None:
        ids = [member.member_id for member in members]
        if len(ids) != len(set(ids)) or any(member_id in self.members for member_id in ids):
            raise ValueError("Member already exists")
        self.members.update({member.member_id: member for member in members})

    def get_member(self, member_id: str) -> LibraryMember | None:
        try:
            return self.members.get(normalize_identifier("Member ID", "Tor", member_id))
        except ValueError:
            return None

    def get_all_members(self) -> list[LibraryMember]:
        return list(self.members.values())

    def get_members(self, offset: int, limit: int) -> list[LibraryMember]:
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("Offset must be a non-negative integer")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer")
        return list(self.members.values())[offset : offset + limit]


class LibraryService:
    """Manage the library's in-memory item collection."""
    ITEM_TYPES = ("Book", "Magazine", "DVD")

    def __init__(self):
        self.items: dict[str, LibraryItem] = {}

    def add_item(self, item: LibraryItem) -> None:
        self.add_items([item])

    def add_items(self, items: list[LibraryItem]) -> None:
        ids = [item.item_id for item in items]
        if len(ids) != len(set(ids)) or any(item_id in self.items for item_id in ids):
            raise ValueError("Item already exists")
        self.items.update({item.item_id: item for item in items})

    def get_item(self, item_id: str) -> LibraryItem | None:
        try:
            return self.items.get(normalize_identifier("Item ID", "BK", item_id))
        except ValueError:
            return None

    def get_all_items(self) -> list[LibraryItem]:
        return list(self.items.values())

    def filter_items(self, item_type: str | None = None, keyword: str | None = None) -> list[LibraryItem]:
        """Return items matching an optional type and title or author keyword."""
        if item_type is not None:
            item_type = self.normalize_item_type(item_type)
        if keyword is not None:
            if not isinstance(keyword, str) or not keyword.strip():
                raise ValueError("Keyword cannot be empty")
            keyword = keyword.strip().casefold()
        return [
            item
            for item in self.items.values()
            if (item_type is None or item.item_type.casefold() == item_type.casefold())
            and (keyword is None or keyword in item.name.casefold() or keyword in (item.author or "").casefold())
        ]

    @classmethod
    def normalize_item_type(cls, value: str) -> str:
        """Return a supported item type with consistent casing."""
        if not isinstance(value, str):
            raise ValueError("Item type must be Book, Magazine, or DVD")
        for item_type in cls.ITEM_TYPES:
            if item_type.casefold() == value.strip().casefold():
                return item_type
        raise ValueError("Item type must be Book, Magazine, or DVD")

    def get_items(self, offset: int, limit: int) -> list[LibraryItem]:
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("Offset must be a non-negative integer")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer")
        return list(self.items.values())[offset : offset + limit]


class LoanService:
    """Manage loan creation, returns, and borrowing limits."""
    def __init__(self, library_service: LibraryService, member_service: MemberService):
        self.library_service, self.member_service, self.loans = library_service, member_service, {}

    def resolve_member(self, member: LibraryMember | str) -> LibraryMember:
        result = self.member_service.get_member(member.member_id if isinstance(member, LibraryMember) else member) if isinstance(member, (LibraryMember, str)) else None
        if result is None:
            raise ValueError("Member not found")
        return result

    def resolve_item(self, item: LibraryItem | str) -> LibraryItem:
        result = self.library_service.get_item(item.item_id if isinstance(item, LibraryItem) else item) if isinstance(item, (LibraryItem, str)) else None
        if result is None:
            raise ValueError("Item not found")
        return result

    def resolve_loan(self, loan: Loan | str) -> Loan:
        result = self.loans.get(loan.loan_id if isinstance(loan, Loan) else loan) if isinstance(loan, (Loan, str)) else None
        if result is None:
            raise ValueError("Loan not found")
        return result

    def next_loan_id(self) -> str:
        number = 1
        while f"LN{number:03}" in self.loans:
            number += 1
        return f"LN{number:03}"

    def create_loan(self, member: LibraryMember | str, item: LibraryItem | str, borrowed_at: datetime | None = None) -> Loan:
        return self.create_loans(member, [item], borrowed_at)[0]

    def create_loans(self, member: LibraryMember | str, items: list[LibraryItem | str], borrowed_at: datetime | None = None) -> list[Loan]:
        library_member, library_items = self.resolve_member(member), [self.resolve_item(item) for item in items]
        ids = [item.item_id for item in library_items]
        if not library_items:
            raise ValueError("Choose at least one item")
        if len(ids) != len(set(ids)):
            raise ValueError("Choose each item only once")
        # Compare the whole requested batch first so a failed request cannot
        # create some loans before discovering the member is over the limit.
        if len(library_items) > self.available_item_slots(library_member):
            raise ValueError("Member has reached their borrowing limit")
        # Check both the cached item flag and loan records. The latter prevents
        # a duplicate active loan if a CSV file has inconsistent item status.
        if any(not item.is_available or self.get_active_loans(item_id=item.item_id) for item in library_items):
            raise ValueError("Item is not available")
        if borrowed_at is not None and not isinstance(borrowed_at, datetime):
            raise ValueError("Borrow date must be a timestamp")
        borrowed_at = borrowed_at or datetime.now()
        loans = []
        for item in library_items:
            loan = Loan(self.next_loan_id(), library_member.member_id, item.item_id, borrowed_at, borrowed_at + timedelta(days=library_member.loan_period()))
            self.loans[loan.loan_id] = loan
            loans.append(loan)
        for item in library_items:
            item.is_available = False
        return loans

    def add_loans(self, loans: list[Loan]) -> None:
        ids, active_items = [loan.loan_id for loan in loans], [loan.item_id for loan in loans if loan.return_date is None]
        if len(ids) != len(set(ids)) or any(loan_id in self.loans for loan_id in ids):
            raise ValueError("Loan already exists")
        if len(active_items) != len(set(active_items)) or any(self.get_active_loans(item_id=item_id) for item_id in active_items):
            raise ValueError("Item already has an active loan")
        for loan in loans:
            self.resolve_member(loan.member_id)
            self.resolve_item(loan.item_id)
        # Validation above is complete before any state changes, avoiding a
        # partially imported CSV file if one loan is invalid.
        self.loans.update({loan.loan_id: loan for loan in loans})
        for item_id in active_items:
            self.resolve_item(item_id).is_available = False

    def get_loan(self, loan_id: str) -> Loan | None:
        try:
            return self.loans.get(normalize_identifier("Loan ID", "LN", loan_id))
        except ValueError:
            return None

    def get_all_loans(self) -> list[Loan]:
        return list(self.loans.values())

    def get_active_loans(self, member_id: str | None = None, item_id: str | None = None) -> list[Loan]:
        try:
            if member_id is not None:
                member_id = normalize_identifier("Member ID", "Tor", member_id)
            if item_id is not None:
                item_id = normalize_identifier("Item ID", "BK", item_id)
        except ValueError:
            return []
        return [loan for loan in self.loans.values() if loan.return_date is None and (member_id is None or loan.member_id == member_id) and (item_id is None or loan.item_id == item_id)]

    def get_overdue_loans(self) -> list[Loan]:
        return [loan for loan in self.get_active_loans() if loan.is_overdue()]

    def get_loans_for_member(self, member: LibraryMember | str) -> list[Loan]:
        library_member = self.resolve_member(member)
        return [
            loan
            for loan in self.loans.values()
            if loan.member_id == library_member.member_id
        ]

    def available_item_slots(self, member: LibraryMember | str) -> int:
        member_id = self.resolve_member(member).member_id
        return self.resolve_member(member).borrowing_limit() - len(self.get_active_loans(member_id=member_id))

    def return_loan(self, loan: Loan | str) -> Loan:
        return self.return_loans([loan])[0]

    def return_loans(self, loans: list[Loan | str]) -> list[Loan]:
        selected = [self.resolve_loan(loan) for loan in loans]
        if not selected:
            raise ValueError("Choose at least one loan")
        if len({loan.loan_id for loan in selected}) != len(selected):
            raise ValueError("Choose each loan only once")
        # A second return would overwrite the original return timestamp and
        # make the loan history unreliable.
        if any(loan.return_date is not None for loan in selected):
            raise ValueError("Loan has already been returned")
        for loan in selected:
            loan.return_date = datetime.now()
            self.resolve_item(loan.item_id).is_available = True
        return selected


class DataLoadError(ValueError):
    """Describe invalid CSV data without exposing a traceback."""
    pass


class CsvRepository:
    """Persist the library state in CSV files."""
    def __init__(self, data_directory: Path = DATA_DIRECTORY):
        self.data_directory = data_directory

    def write_rows(self, filename: str, rows: list[dict[str, str]]) -> None:
        try:
            with (self.data_directory / filename).open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=FILE_HEADERS[filename])
                writer.writeheader()
                writer.writerows(rows)
        except (OSError, csv.Error) as error:
            raise OSError(f"Could not save {filename}: {error}") from error

    def save_members(self, members: list[LibraryMember]) -> None:
        self.write_rows("members.csv", [{"membership_type": member.membership_name, "name": member.name, "dob": member.dob.strftime(DATE_FORMAT), "email": member.email, "phone": member.phone, "member_id": member.member_id, "registered_at": member.registered_at.strftime(DATE_FORMAT)} for member in members])

    def save_items(self, items: list[LibraryItem]) -> None:
        self.write_rows("items.csv", [{"item_id": item.item_id, "name": item.name, "item_type": item.item_type, "author": item.author or "", "is_available": str(item.is_available).lower()} for item in items])

    def save_loans(self, loans: list[Loan]) -> None:
        self.write_rows("loans.csv", [{"loan_id": loan.loan_id, "member_id": loan.member_id, "item_id": loan.item_id, "borrow_date": loan.borrow_date.strftime(DATE_TIME_FORMAT), "due_date": loan.due_date.strftime(DATE_TIME_FORMAT), "return_date": loan.return_date.strftime(DATE_TIME_FORMAT) if loan.return_date else ""} for loan in loans])

    def save_loan_state(self, loans: list[Loan], items: list[LibraryItem]) -> None:
        self.save_loans(loans)
        self.save_items(items)


def read_rows(filename: str) -> list[tuple[int, dict[str, str]]]:
    """Read a CSV file after checking its required headers."""
    try:
        with (DATA_DIRECTORY / filename).open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            # Validate headers first so row-level errors can identify the
            # correct field instead of failing later with an unclear KeyError.
            missing = set(FILE_HEADERS[filename]) - set(reader.fieldnames or [])
            if missing:
                raise DataLoadError(f"{filename} is missing required column(s): {', '.join(sorted(missing))}")
            return list(enumerate(reader, start=2))
    except FileNotFoundError as error:
        raise DataLoadError(f"Required data file is missing: {filename}") from error
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise DataLoadError(f"Could not read {filename}: {error}") from error


def require_fields(row: dict[str, str], *names: str) -> None:
    """Require non-empty string values for the requested columns."""
    for name in names:
        if not isinstance(row.get(name), str) or not row[name].strip():
            raise ValueError(f"{name} cannot be empty")


def parse_boolean(value: str) -> bool:
    """Convert the CSV availability value to a boolean."""
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("Availability must be true or false")


def parse_datetime(value: str) -> datetime:
    """Parse a persisted loan timestamp."""
    return datetime.strptime(value, DATE_TIME_FORMAT)


def load_items() -> list[LibraryItem]:
    """Load and validate catalog items from CSV."""
    result = []
    for number, row in read_rows("items.csv"):
        try:
            require_fields(row, "item_id", "name", "item_type", "is_available")
            result.append(LibraryItem(row["item_id"], row["name"], row["item_type"], row["author"] or None, parse_boolean(row["is_available"])))
        except (KeyError, ValueError) as error:
            raise DataLoadError(f"Invalid items.csv row {number}: {error}") from error
    return result


def load_members() -> list[LibraryMember]:
    """Load and validate members from CSV."""
    result, classes = [], {"Normal": NormalMember, "Premium": PremiumMember}
    for number, row in read_rows("members.csv"):
        try:
            require_fields(row, "membership_type", "name", "dob", "email", "phone", "member_id", "registered_at")
            member_class = classes.get(row["membership_type"])
            if member_class is None:
                raise ValueError("Membership type must be Normal or Premium")
            result.append(member_class(row["name"], row["dob"], row["email"], row["phone"], row["member_id"], row["registered_at"]))
        except (KeyError, ValueError) as error:
            raise DataLoadError(f"Invalid members.csv row {number}: {error}") from error
    return result


def load_loans() -> list[Loan]:
    """Load and validate loans from CSV."""
    result = []
    for number, row in read_rows("loans.csv"):
        try:
            require_fields(row, "loan_id", "member_id", "item_id", "borrow_date", "due_date")
            result.append(Loan(row["loan_id"], row["member_id"], row["item_id"], parse_datetime(row["borrow_date"]), parse_datetime(row["due_date"]), parse_datetime(row["return_date"]) if row["return_date"] else None))
        except (KeyError, ValueError) as error:
            raise DataLoadError(f"Invalid loans.csv row {number}: {error}") from error
    return result


def load_data(library: LibraryService, members: MemberService, loans: LoanService) -> None:
    """Load a complete, internally consistent library state."""
    items, loaded_members, loaded_loans = load_items(), load_members(), load_loans()
    member_ids, item_ids = {member.member_id for member in loaded_members}, {item.item_id for item in items}
    for number, loan in enumerate(loaded_loans, start=2):
        if loan.member_id not in member_ids:
            raise DataLoadError(f"Invalid loans.csv row {number}: member {loan.member_id} does not exist")
        if loan.item_id not in item_ids:
            raise DataLoadError(f"Invalid loans.csv row {number}: item {loan.item_id} does not exist")
    # Item availability is duplicated in items.csv for fast display, so it
    # must agree with the source-of-truth active-loan records on startup.
    active_items = {loan.item_id for loan in loaded_loans if loan.return_date is None}
    for item in items:
        if item.is_available == (item.item_id in active_items):
            expected = "borrowed" if item.item_id in active_items else "available"
            raise DataLoadError(f"Invalid items.csv: item {item.item_id} should be marked {expected} to match loans.csv")
    try:
        library.add_items(items)
        members.register_members(loaded_members)
        loans.add_loans(loaded_loans)
    except ValueError as error:
        raise DataLoadError(f"Invalid CSV data: {error}") from error


def report_summary(data_directory: Path = DATA_DIRECTORY, report_directory: Path = REPORT_DIRECTORY):
    """Create report summaries and a most-borrowed chart from CSV data."""
    os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_DIRECTORY / ".matplotlib"))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import pandas as pd
    except ImportError as error:
        raise ValueError(
            "CSV analytics requires pandas and matplotlib. Install requirements.txt."
        ) from error
    try:
        loans = pd.read_csv(data_directory / "loans.csv", dtype=str, keep_default_na=False)
        items = pd.read_csv(data_directory / "items.csv", dtype=str, keep_default_na=False)
    except (FileNotFoundError, OSError, pd.errors.ParserError) as error:
        raise ValueError(f"Could not create reports: {error}") from error
    if loans.empty or items.empty:
        return {}, None
    merged = loans.merge(items[["item_id", "name", "item_type"]], on="item_id", how="left")
    summary = {
        "Loans per category": merged.groupby("item_type").size().sort_values(ascending=False),
        "Loans per member": loans.groupby("member_id").size().sort_values(ascending=False),
        "Most borrowed items": merged.groupby(["item_id", "name"]).size().sort_values(ascending=False),
        "Loan status": loans["return_date"].eq("").map({True: "Active", False: "Returned"}).value_counts(),
    }
    report_directory.mkdir(parents=True, exist_ok=True)
    chart_path = report_directory / "most_borrowed.png"
    figure, axis = plt.subplots(figsize=(10, 5))
    popular = summary["Most borrowed items"]
    axis.bar([f"{item_id}: {name}" for item_id, name in popular.index], popular.values, color="#287d70")
    axis.set(title="Most Borrowed Library Items", xlabel="Item", ylabel="Loans")
    axis.tick_params(axis="x", labelrotation=35)
    figure.tight_layout()
    figure.savefig(chart_path, dpi=150)
    plt.close(figure)
    return summary, chart_path


def prompt(label: str) -> str:
    """Read one trimmed console response."""
    return input(f"{label}: ").strip()


def clear_screen() -> None:
    """Clear the terminal before rendering a new screen."""
    # 3J clears saved terminal lines in supported emulators; 2J and H reset
    # the visible view, giving each screen a stable console-app layout.
    print("\033[3J\033[2J\033[H", end="")


def show_table(headers: list[str], descriptions: list[dict[str, str]]) -> None:
    """Render model describe() values as an aligned terminal table."""
    rows = [[description[header] for header in headers] for description in descriptions]
    visible = lambda text: re.sub(r"\x1b\[[0-9;]*m", "", text)
    widths = [
        max(len(visible(header)), *(len(visible(row[index])) for row in rows))
        for index, header in enumerate(headers)
    ]
    divider = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def render_row(values: list[str]) -> str:
        return "|" + "|".join(
            f" {value}{' ' * (widths[index] - len(visible(value)))} "
            for index, value in enumerate(values)
        ) + "|"

    print(divider)
    print(render_row(headers))
    print(divider)
    for row in rows:
        print(render_row(row))
    print(divider)


def acknowledge() -> None:
    """Keep the current message visible until the user continues."""
    input("\nPress Enter to continue.")


def save_members(members: MemberService) -> None:
    """Save the current members to CSV."""
    CsvRepository().save_members(members.get_all_members())


def save_items(library: LibraryService) -> None:
    """Save the current items to CSV."""
    CsvRepository().save_items(library.get_all_items())


def save_loans(library: LibraryService, loans: LoanService) -> None:
    """Save the current loans and item availability to CSV."""
    CsvRepository().save_loan_state(loans.get_all_loans(), library.get_all_items())


def register_member(members: MemberService) -> None:
    """Collect and save one new member."""
    member_class = {"1": NormalMember, "2": PremiumMember}.get(prompt("Membership type (1 Normal, 2 Premium)"))
    if member_class is None:
        raise ValueError("Choose 1 for Normal or 2 for Premium")
    members.register(member_class(prompt("Name"), prompt("Date of birth (DD/MM/YYYY)"), prompt("Email"), prompt("Phone"), prompt("Member ID"), date.today().strftime(DATE_FORMAT)))
    save_members(members)
    print(f"{GREEN}Member registered.{RESET}")
    acknowledge()


def add_item(library: LibraryService) -> None:
    """Collect and save one new catalog item."""
    library.add_item(LibraryItem(prompt("Item ID"), prompt("Name"), prompt("Item type"), prompt("Author")))
    save_items(library)
    print(f"{GREEN}Item added.{RESET}")
    acknowledge()


def borrow_items(library: LibraryService, members: MemberService, loans: LoanService) -> None:
    """Borrow one or more selected items for a member."""
    member_id = prompt("Member ID")
    item_ids = [item_id.strip() for item_id in prompt("Item IDs (comma-separated)").split(",") if item_id.strip()]
    created = loans.create_loans(member_id, item_ids)
    save_loans(library, loans)
    print(f"{GREEN}Borrowed {len(created)} item(s).{RESET}")
    acknowledge()


def return_items(library: LibraryService, loans: LoanService) -> None:
    """Return one or more selected loans."""
    loan_ids = [loan_id.strip() for loan_id in prompt("Loan IDs (comma-separated)").split(",") if loan_id.strip()]
    returned = loans.return_loans(loan_ids)
    save_loans(library, loans)
    print(f"{GREEN}Returned {len(returned)} loan(s).{RESET}")
    acknowledge()


def show_records(title: str, records: list, describe) -> None:
    """Display record descriptions or a consistent empty state."""
    clear_screen()
    print(f"\n{title}\n{'=' * len(title)}")
    if not records:
        print("No records found.")
        acknowledge()
        return
    descriptions = [describe(record) for record in records]
    show_table(list(descriptions[0]), descriptions)
    acknowledge()


def show_report() -> None:
    """Display the analytics summary and chart location."""
    summary, chart_path = report_summary()
    clear_screen()
    print("\nCSV analytics\n=============")
    if not summary:
        print("No item and loan records are available for a report yet.")
        acknowledge()
        return
    labels = {
        "Loans per category": "Category",
        "Loans per member": "Member ID",
        "Most borrowed items": "Item",
        "Loan status": "Status",
    }
    for title, counts in summary.items():
        print(f"\n{title}")
        rows = []
        for label, count in counts.items():
            label = " — ".join(label) if isinstance(label, tuple) else label
            rows.append({labels[title]: str(label), "Loans": str(count)})
        show_table([labels[title], "Loans"], rows)
    print(f"\nChart saved to: {chart_path}")
    acknowledge()


def show_filter_menu(library: LibraryService, loans: LoanService) -> None:
    """Show the item and loan filter options."""
    while True:
        clear_screen()
        print("\nFilter / search\n===============\n1. Loans for a member\n2. Items by type\n3. Search items by keyword\n0. Back")
        choice = prompt("Select an option")
        if choice == "0":
            return
        try:
            if choice == "1":
                show_records("Loans for member", loans.get_loans_for_member(prompt("Member ID")), lambda loan: loan.describe())
            elif choice == "2":
                item_type = prompt("Item type (Book, Magazine, or DVD)")
                show_records(f"Items · {library.normalize_item_type(item_type)}", library.filter_items(item_type=item_type), lambda item: item.describe())
            elif choice == "3":
                keyword = prompt("Keyword")
                show_records(f'Items matching "{keyword}"', library.filter_items(keyword=keyword), lambda item: item.describe())
            else:
                print("Error: Choose 1, 2, 3, or 0.")
                acknowledge()
        except ValueError as error:
            print(f"Error: {error}")
            acknowledge()


def main() -> None:
    """Run the standalone console application."""
    library, members = LibraryService(), MemberService()
    loans = LoanService(library, members)
    try:
        load_data(library, members, loans)
    except DataLoadError as error:
        print(f"Error: {error}")
        acknowledge()
        return
    while True:
        clear_screen()
        print("\nLibrary Management System\n1. Borrow items\n2. Register member\n3. Show members\n4. Add item\n5. Show items\n6. Show loans\n7. Return loans\n8. Overdue loans\n9. CSV analytics report\n10. Filter / search\n0. Quit")
        choice = prompt("Select an option")
        try:
            if choice == "0":
                print("Goodbye!")
                return
            if choice == "1":
                borrow_items(library, members, loans)
            elif choice == "2":
                register_member(members)
            elif choice == "3":
                show_records("Members", members.get_all_members(), lambda member: member.describe())
            elif choice == "4":
                add_item(library)
            elif choice == "5":
                show_records("Items", library.get_all_items(), lambda item: item.describe())
            elif choice == "6":
                show_records("Loans", loans.get_all_loans(), lambda loan: loan.describe())
            elif choice == "7":
                return_items(library, loans)
            elif choice == "8":
                show_records("Overdue loans", loans.get_overdue_loans(), lambda loan: loan.describe())
            elif choice == "9":
                show_report()
            elif choice == "10":
                show_filter_menu(library, loans)
            else:
                print("Choose an option from the menu.")
                acknowledge()
        except (OSError, ValueError) as error:
            print(f"Error: {error}")
            acknowledge()


def make_member(member_id: str, member_type=NormalMember) -> LibraryMember:
    """Create a valid member fixture for tests."""
    return member_type("Test Member", "01/01/1990", f"{member_id}@example.com", "0400 000 000", member_id, "01/01/2026")


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.library, self.members = LibraryService(), MemberService()
        self.members.register_members([make_member("Tor001"), make_member("Tor002", PremiumMember)])
        self.library.add_items([LibraryItem("BK001", "One", "Book"), LibraryItem("BK002", "Two", "Book"), LibraryItem("BK003", "Three", "DVD")])
        self.loans = LoanService(self.library, self.members)

    def test_borrow_sets_availability_and_normal_member_due_date(self):
        borrowed_at = datetime(2026, 4, 1, 9, 30)
        loan = self.loans.create_loan("Tor001", "BK001", borrowed_at)
        self.assertEqual(loan.due_date, borrowed_at + timedelta(days=7))
        self.assertFalse(self.library.get_item("BK001").is_available)
        self.assertEqual(self.loans.available_item_slots("Tor001"), 4)

    def test_premium_member_has_fourteen_day_loan(self):
        borrowed_at = datetime(2026, 4, 1, 9, 30)
        self.assertEqual(self.loans.create_loan("Tor002", "BK001", borrowed_at).due_date, borrowed_at + timedelta(days=14))

    def test_cannot_borrow_an_active_or_duplicate_item(self):
        self.loans.create_loan("Tor001", "BK001", datetime(2026, 4, 1))
        with self.assertRaisesRegex(ValueError, "Item is not available"):
            self.loans.create_loan("Tor002", "BK001", datetime(2026, 4, 2))
        with self.assertRaisesRegex(ValueError, "Choose each item only once"):
            self.loans.create_loans("Tor002", ["BK002", "BK002"])

    def test_return_makes_item_available_and_rejects_second_return(self):
        loan = self.loans.create_loan("Tor001", "BK001", datetime(2026, 4, 1))
        self.assertIsNotNone(self.loans.return_loan(loan).return_date)
        self.assertTrue(self.library.get_item("BK001").is_available)
        with self.assertRaisesRegex(ValueError, "already been returned"):
            self.loans.return_loan(loan)

    def test_historical_duplicate_active_item_is_rejected(self):
        self.loans.add_loans([Loan("LN001", "Tor001", "BK001", datetime(2026, 1, 1), datetime(2026, 1, 8))])
        with self.assertRaisesRegex(ValueError, "active loan"):
            self.loans.add_loans([Loan("LN002", "Tor002", "BK001", datetime(2026, 1, 2), datetime(2026, 1, 9))])

    def test_duplicate_member_and_item_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Member already exists"):
            self.members.register(make_member("Tor001"))
        with self.assertRaisesRegex(ValueError, "Item already exists"):
            self.library.add_item(LibraryItem("BK001", "Duplicate", "Book"))

    def test_identifier_variants_use_one_canonical_id(self):
        member = make_member("Tor-00001")
        item = LibraryItem("BK-01", "Variant", "Book")
        loan = Loan(
            "LN-1", "Tor-01", "BK-00001", datetime(2026, 1, 1), datetime(2026, 1, 8)
        )

        self.assertEqual(member.member_id, "Tor001")
        self.assertEqual(item.item_id, "BK001")
        self.assertEqual((loan.loan_id, loan.member_id, loan.item_id), ("LN001", "Tor001", "BK001"))
        self.assertEqual(make_member("Tor1000").member_id, "Tor1000")
        self.assertEqual(LibraryItem("BK1000", "Large", "Book").item_id, "BK1000")
        self.assertEqual(self.members.get_member("Tor-1"), self.members.get_member("Tor001"))
        self.assertEqual(self.library.get_item("BK-0001").item_id, "BK001")

        with self.assertRaisesRegex(ValueError, "Member already exists"):
            self.members.register(member)

    def test_loan_ids_continue_after_999(self):
        loans = [
            Loan(
                f"LN{number:03}",
                "Tor001",
                "BK001",
                datetime(2026, 1, 1),
                datetime(2026, 1, 8),
                datetime(2026, 1, 5),
            )
            for number in range(1, 1000)
        ]
        self.loans.add_loans(loans)

        self.assertEqual(self.loans.next_loan_id(), "LN1000")

    def test_filter_items_by_type_ignores_case(self):
        self.assertEqual(
            [item.item_id for item in self.library.filter_items(item_type="bOoK")],
            ["BK001", "BK002"],
        )

    def test_filter_items_by_keyword_matches_title_and_author(self):
        self.library.add_item(LibraryItem("BK004", "The Hobbit", "Book", "J.R.R. Tolkien"))
        self.assertEqual([item.item_id for item in self.library.filter_items(keyword="TOLKIEN")], ["BK004"])
        self.assertEqual([item.item_id for item in self.library.filter_items(keyword="hobbit")], ["BK004"])

    def test_get_loans_for_member_includes_active_and_returned_loans(self):
        returned_loan = self.loans.create_loan("Tor001", "BK001", datetime(2026, 1, 1))
        self.loans.return_loan(returned_loan)
        active_loan = self.loans.create_loan("Tor001", "BK002", datetime(2026, 1, 2))
        self.assertEqual(self.loans.get_loans_for_member("Tor001"), [returned_loan, active_loan])

    def test_get_loans_for_unknown_member_raises_an_error(self):
        with self.assertRaisesRegex(ValueError, "Member not found"):
            self.loans.get_loans_for_member("Tor999")


class CsvPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.repository = CsvRepository(self.directory)

    def write_csv(self, filename, headers, rows):
        with (self.directory / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

    def test_new_ids_do_not_overwrite_nonsequential_history(self):
        library, members = LibraryService(), MemberService()
        members.register(make_member("Tor001"))
        library.add_items([LibraryItem("BK001", "One", "Book"), LibraryItem("BK002", "Two", "Book"), LibraryItem("BK003", "Three", "Book")])
        loans = LoanService(library, members)
        loans.add_loans([Loan("LN002", "Tor001", "BK001", datetime(2026, 1, 1), datetime(2026, 1, 8), datetime(2026, 1, 5))])
        self.assertEqual([loan.loan_id for loan in loans.create_loans("Tor001", ["BK002", "BK003"])], ["LN001", "LN003"])
        self.assertEqual(len(loans.get_all_loans()), 3)

    def test_membership_limits_and_periods(self):
        self.assertEqual((make_member("Tor002").borrowing_limit(), make_member("Tor002").loan_period()), (5, 7))
        self.assertEqual((make_member("Tor003", PremiumMember).borrowing_limit(), make_member("Tor003", PremiumMember).loan_period()), (7, 14))

    def test_duplicate_historical_loan_ids_are_rejected(self):
        library, members = LibraryService(), MemberService()
        members.register(make_member("Tor001"))
        library.add_items([LibraryItem("BK001", "One", "Book"), LibraryItem("BK002", "Two", "Book")])
        loans = LoanService(library, members)
        loans.add_loans([Loan("LN001", "Tor001", "BK001", datetime(2026, 1, 1), datetime(2026, 1, 8))])
        with self.assertRaisesRegex(ValueError, "Loan already exists"):
            loans.add_loans([Loan("LN001", "Tor001", "BK002", datetime(2026, 1, 2), datetime(2026, 1, 9))])

    def test_saved_register_borrow_return_reload(self):
        library, members = LibraryService(), MemberService()
        loans = LoanService(library, members)
        member, item = make_member("Tor001"), LibraryItem("BK001", "One", "Book")
        members.register(member)
        library.add_item(item)
        self.repository.save_members(members.get_all_members())
        self.repository.save_loan_state([], library.get_all_items())
        loan = loans.create_loan(member, item, datetime(2026, 2, 1))
        self.repository.save_loan_state(loans.get_all_loans(), library.get_all_items())
        loans.return_loan(loan)
        self.repository.save_loan_state(loans.get_all_loans(), library.get_all_items())
        reloaded_library, reloaded_members = LibraryService(), MemberService()
        reloaded_loans = LoanService(reloaded_library, reloaded_members)
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            load_data(reloaded_library, reloaded_members, reloaded_loans)
        self.assertIsNotNone(reloaded_members.get_member("Tor001"))
        self.assertTrue(reloaded_library.get_item("BK001").is_available)
        self.assertIsNotNone(reloaded_loans.get_loan("LN001").return_date)

    def test_legacy_identifier_variants_load_as_matching_relationships(self):
        self.write_csv(
            "members.csv",
            FILE_HEADERS["members.csv"],
            [
                {
                    "membership_type": "Normal",
                    "name": "Test Member",
                    "dob": "01/01/1990",
                    "email": "member@example.com",
                    "phone": "0400 000 000",
                    "member_id": "Tor-00001",
                    "registered_at": "01/01/2026",
                }
            ],
        )
        self.write_csv(
            "items.csv",
            FILE_HEADERS["items.csv"],
            [
                {
                    "item_id": "BK-1",
                    "name": "One",
                    "item_type": "Book",
                    "author": "",
                    "is_available": "false",
                }
            ],
        )
        self.write_csv(
            "loans.csv",
            FILE_HEADERS["loans.csv"],
            [
                {
                    "loan_id": "LN-01",
                    "member_id": "Tor-1",
                    "item_id": "BK-00001",
                    "borrow_date": "01/01/2026 10:00",
                    "due_date": "08/01/2026 10:00",
                    "return_date": "",
                }
            ],
        )

        library = LibraryService()
        members = MemberService()
        loans = LoanService(library, members)
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            load_data(library, members, loans)

        self.assertIsNotNone(members.get_member("Tor001"))
        self.assertIsNotNone(library.get_item("BK00001"))
        self.assertIsNotNone(loans.get_loan("LN-1"))

    def test_missing_file_is_explained(self):
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory), self.assertRaisesRegex(DataLoadError, "Required data file is missing: items.csv"):
            load_data(LibraryService(), MemberService(), LoanService(LibraryService(), MemberService()))

    def test_missing_headers_are_explained(self):
        self.write_csv("items.csv", ["item_id"], [{"item_id": "BK001"}])
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory), self.assertRaisesRegex(DataLoadError, "missing required column"):
            load_data(LibraryService(), MemberService(), LoanService(LibraryService(), MemberService()))

    def test_malformed_row_identifies_its_file_and_row(self):
        self.write_csv("items.csv", FILE_HEADERS["items.csv"], [{"item_id": "BK001", "name": "One", "item_type": "Book", "author": "", "is_available": "yes"}])
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory), self.assertRaisesRegex(DataLoadError, "items.csv row 2"):
            load_items()

    def test_short_row_identifies_its_file_and_row(self):
        (self.directory / "items.csv").write_text("item_id,name,item_type,author,is_available\nBK001,One\n", encoding="utf-8")
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory), self.assertRaisesRegex(DataLoadError, "items.csv row 2: item_type"):
            load_items()

    def test_invalid_utf8_identifies_the_file(self):
        (self.directory / "items.csv").write_bytes(b"item_id,name\n\xff")
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory), self.assertRaisesRegex(DataLoadError, "Could not read items.csv"):
            load_items()

    def test_missing_loan_reference_identifies_its_row(self):
        self.repository.save_members([make_member("Tor001")])
        self.repository.save_items([LibraryItem("BK001", "One", "Book")])
        self.write_csv("loans.csv", FILE_HEADERS["loans.csv"], [{"loan_id": "LN001", "member_id": "Tor999", "item_id": "BK001", "borrow_date": "01/01/2026 10:00", "due_date": "08/01/2026 10:00", "return_date": ""}])
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory), self.assertRaisesRegex(DataLoadError, "loans.csv row 2: member Tor999"):
            library, members = LibraryService(), MemberService()
            load_data(library, members, LoanService(library, members))


class ReportServiceTests(unittest.TestCase):
    def test_missing_analytics_packages_show_a_clear_error(self):
        original_import = __import__

        def import_without_analytics(name, *args, **kwargs):
            if name in ("matplotlib", "pandas"):
                raise ImportError
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=import_without_analytics):
            with self.assertRaisesRegex(ValueError, "requires pandas and matplotlib"):
                report_summary()

    def test_pandas_counts_and_chart_are_created(self):
        directory = Path(tempfile.mkdtemp())
        repository = CsvRepository(directory)
        repository.save_items([LibraryItem("BK001", "Book One", "Book", "Author"), LibraryItem("BK002", "Film One", "DVD", "Director")])
        repository.save_loans([Loan("LN001", "Tor001", "BK001", datetime(2026, 1, 1, 10), datetime(2026, 1, 8, 10)), Loan("LN002", "Tor001", "BK001", datetime(2026, 1, 10, 10), datetime(2026, 1, 17, 10), datetime(2026, 1, 15, 10)), Loan("LN003", "Tor002", "BK002", datetime(2026, 2, 1, 10), datetime(2026, 2, 8, 10))])
        summary, chart_path = report_summary(directory, directory / "reports")
        self.assertEqual(summary["Loans per category"].to_dict(), {"Book": 2, "DVD": 1})
        self.assertEqual(summary["Loan status"].to_dict(), {"Active": 2, "Returned": 1})
        self.assertTrue(chart_path.is_file())


if __name__ == "__main__":
    if "--test" in sys.argv:
        unittest.main(argv=[sys.argv[0]])
    else:
        main()
