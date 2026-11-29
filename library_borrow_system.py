"""Flattened Library Borrow System. Run tests with: python library_borrow_system.py --test."""

from __future__ import annotations


# Source: constants/theme.py

"""Shared ANSI colour codes for terminal screens."""

RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[96m"
BLUE = "\033[94m"
GREEN = "\033[92m"
RED = "\033[91m"
GRAY = "\033[90m"

# Source: utils/identifiers.py

import re


def normalize_identifier(label: str, prefix: str, value: str) -> str:
    """Handle normalize identifier."""
    if not isinstance(value, str):
        raise ValueError(f"Invalid {label}")

    match = re.fullmatch(rf"{re.escape(prefix)}-?(\d+)", value.strip())

    if match is None or int(match.group(1)) < 1:
        raise ValueError(f"Invalid {label}")

    return f"{prefix}{int(match.group(1)):03}"

# Source: utils/check_date_valid.py

"""Date validation shared by the library member models and registration flow."""

from datetime import date


def check_date_validity(value: str, max_date: date | None = None) -> bool:
    """Return whether a DD/MM/YYYY value is a real date within an optional upper bound."""
    parts = value.split("/")

    # Reject incomplete values before unpacking and before attempting a date
    # conversion, which gives the UI one predictable validation result.
    if len(parts) != 3:
        return False

    day, month, year = parts

    # Enforce the displayed DD/MM/YYYY format rather than accepting 1/1/2026.
    if (len(day), len(month), len(year)) != (2, 2, 4):
        return False

    if not all(part.isascii() and part.isdigit() for part in parts):
        return False

    try:
        check_date = date(int(year), int(month), int(day))
        return max_date is None or check_date <= max_date
    # Keep expected failures in this operation recoverable.
    except ValueError:
        return False

# Source: models/person.py

"""Base model for people stored by the library system."""

from datetime import date, datetime


class Person:
    """Store and validate a person's contact details."""

    def __init__(self, name: str, dob: str, phone: str, email: str):
        """Create a person from validated identity and contact information."""
        self.name = name
        self.dob = dob
        self.phone = phone
        self.email = email

    @property
    def name(self):
        """Handle name."""
        return self.__name

    @name.setter
    def name(self, value: str):
        # The setter is used by __init__ and by later assignments, so a Person
        # cannot be created valid and then changed into an invalid state.
        """Handle name."""
        if not value.strip():
            raise ValueError("Name cannot be empty")
        self.__name = value.strip()

    @property
    def dob(self):
        """Handle dob."""
        return self.__dob

    @dob.setter
    def dob(self, value: str):
        # Use today's date as the upper bound because a valid format alone
        # would still allow a date of birth in the future.
        """Handle dob."""
        if not check_date_validity(value=value.strip(), max_date=date.today()):
            raise ValueError("Invalid date of birth")
        self.__dob = datetime.strptime(value, "%d/%m/%Y").date()

    @property
    def phone(self):
        """Handle phone."""
        return self.__phone

    @phone.setter
    def phone(self, value: str):
        """Handle phone."""
        if not value.strip():
            raise ValueError("Phone cannot be empty")
        self.__phone = value.strip()

    @property
    def email(self):
        """Handle email."""
        return self.__email

    @email.setter
    def email(self, value: str):
        """Handle email."""
        if "@" not in value.strip():
            raise ValueError("Invalid email")
        self.__email = value.strip()

    def describe(self) -> str:
        """Handle describe."""
        return (
            f"Name: {self.name}\n"
            f"Date of birth: {self.dob:%d/%m/%Y}\n"
            f"Email: {self.email}\n"
            f"Phone: {self.phone}"
        )

# Source: models/library_member.py

"""Library member model built on the shared person details."""

from datetime import date, datetime



class LibraryMember(Person):
    """Represent a registered library member and their membership details."""

    def __init__(
        self,
        name: str,
        dob: str,
        email: str,
        phone: str,
        member_id: str,
        registered_at: str,
    ):
        """Create a member with a unique member ID and registration date."""
        super().__init__(name=name, dob=dob, phone=phone, email=email)
        self.__member_id = self.validate_member_id(member_id)
        self.registered_at = registered_at

    @property
    def member_id(self):
        # A member ID is read-only because loans store it as their relationship
        # key; changing it would leave existing loans pointing nowhere.
        """Handle member id."""
        return self.__member_id

    @staticmethod
    def validate_member_id(value: str) -> str:
        """Validate member id."""
        return normalize_identifier("Member ID", "Tor", value)

    @property
    def registered_at(self):
        """Handle registered at."""
        return self.__registered_at

    @registered_at.setter
    def registered_at(self, value):
        # Assigning through this setter in __init__ means the same validation
        # also applies if registration data is changed later.
        """Handle registered at."""
        if not check_date_validity(value=value, max_date=date.today()):
            raise ValueError("Invalid date")
        self.__registered_at = datetime.strptime(value, "%d/%m/%Y").date()

    def describe(self) -> dict[str, str]:
        """Handle describe."""
        return {
            "Member ID": self.member_id,
            "Name": self.name,
            "Type": self.membership_name,
            "Email": self.email,
            "Phone": self.phone,
            "Registered": f"{self.registered_at:%d/%m/%Y}",
        }

    @property
    def membership_name(self) -> str:
        """Handle membership name."""
        raise NotImplementedError

    def loan_period(self) -> int:
        """Handle loan period."""
        raise NotImplementedError

    def borrowing_limit(self) -> int:
        """Handle borrowing limit."""
        raise NotImplementedError


class NormalMember(LibraryMember):
    """Represent normal member."""
    @property
    def membership_name(self) -> str:
        """Handle membership name."""
        return "Normal"

    def loan_period(self) -> int:
        """Handle loan period."""
        return 7

    def borrowing_limit(self) -> int:
        """Handle borrowing limit."""
        return 5


class PremiumMember(LibraryMember):
    """Represent premium member."""
    @property
    def membership_name(self) -> str:
        """Handle membership name."""
        return "Premium"

    def loan_period(self) -> int:
        """Handle loan period."""
        return 14

    def borrowing_limit(self) -> int:
        """Handle borrowing limit."""
        return 7

# Source: models/library_item.py



class LibraryItem:
    """Represent one catalogued item and its availability."""
    def __init__(
        self,
        item_id: str,
        name: str,
        item_type: str,
        author: str | None = None,
        is_available: bool = True,
    ):
        """Initialize this object."""
        self.__item_id = normalize_identifier("Item ID", "BK", item_id)
        self.name = self.validate_value("Name", name)
        self.item_type = self.validate_value("Item type", item_type)
        self.author = self.validate_optional_value(author)
        self.is_available = self.validate_availability(is_available)

    @property
    def item_id(self) -> str:
        # Item IDs are used by loan records, so expose them without allowing
        # callers to change the relationship key after creation.
        """Handle item id."""
        return self.__item_id

    @staticmethod
    def validate_value(label: str, value: str) -> str:
        """Validate value."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} cannot be empty")

        return value.strip()

    @staticmethod
    def validate_optional_value(value: str | None) -> str | None:
        """Validate optional value."""
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValueError("Author must be a string")

        return value.strip() or None

    @staticmethod
    def validate_availability(value: bool) -> bool:
        """Validate availability."""
        if not isinstance(value, bool):
            raise ValueError("Availability must be a boolean")

        return value

    def describe(self, selected: bool = False) -> dict[str, str]:
        # The colour gives users an immediate availability signal while the
        # text still communicates the status in terminals without ANSI colour.
        """Handle describe."""
        if selected:
            status = f"{BLUE}Selected{RESET}"
        elif self.is_available:
            status = f"{GREEN}Available{RESET}"
        else:
            status = f"{RED}Borrowed{RESET}"
        author = self.author or "Not specified"

        return {
            "Item ID": self.item_id,
            "Name": self.name,
            "Type": self.item_type,
            "Author": author,
            "Status": status,
        }

# Source: models/loan.py

from datetime import datetime



class Loan:
    """Represent one item loaned to one member."""
    def __init__(
        self,
        loan_id: str,
        member_id: str,
        item_id: str,
        borrow_date: datetime,
        due_date: datetime,
        return_date: datetime | None = None,
    ):
        """Initialize this object."""
        self.__loan_id = normalize_identifier("Loan ID", "LN", loan_id)
        self.__member_id = normalize_identifier("Member ID", "Tor", member_id)
        self.__item_id = normalize_identifier("Item ID", "BK", item_id)
        self.borrow_date = self.validate_date("Borrow date", borrow_date)
        self.due_date = self.validate_date("Due date", due_date)
        self.return_date = self.validate_optional_date(return_date)

        # A loan cannot be due before it starts; this catches corrupt CSV data
        # as well as invalid values entered through the application.
        if self.due_date < self.borrow_date:
            raise ValueError("Due date cannot be before the borrow date")

        # Active loans have no return date. Once present, it must belong to
        # this loan rather than occurring before it was borrowed.
        if self.return_date is not None and self.return_date < self.borrow_date:
            raise ValueError("Return date cannot be before the borrow date")

    @property
    def loan_id(self) -> str:
        # Keep relationship IDs read-only so historical CSV loan records stay
        # internally consistent after a Loan has been created.
        """Handle loan id."""
        return self.__loan_id

    @property
    def member_id(self) -> str:
        """Handle member id."""
        return self.__member_id

    @property
    def item_id(self) -> str:
        """Handle item id."""
        return self.__item_id

    @staticmethod
    def validate_date(label: str, value: datetime) -> datetime:
        """Validate date."""
        if not isinstance(value, datetime):
            raise ValueError(f"{label} must be a timestamp")

        return value

    @classmethod
    def validate_optional_date(cls, value: datetime | None) -> datetime | None:
        """Validate optional date."""
        if value is None:
            return None

        return cls.validate_date("Return date", value)

    def is_overdue(self, now: datetime | None = None) -> bool:
        """Handle is overdue."""
        return self.return_date is None and self.due_date < (now or datetime.now())

    def describe(self) -> dict[str, str]:
        """Handle describe."""
        returned = "Not returned"

        if self.return_date is not None:
            returned = self.return_date.strftime("%d/%m/%Y %H:%M")

        return {
            "Loan ID": self.loan_id,
            "Member ID": self.member_id,
            "Item ID": self.item_id,
            "Borrowed": f"{self.borrow_date:%d/%m/%Y %H:%M}",
            "Due": f"{self.due_date:%d/%m/%Y %H:%M}",
            "Returned": returned,
        }

# Source: services/library/library_service.py



class LibraryService:
    """Store and query the in-memory item collection."""
    ITEM_TYPES = ("Book", "Magazine", "DVD")

    def __init__(self):
        """Initialize this object."""
        self.__items: dict[str, LibraryItem] = {}

    def add_item(self, item: LibraryItem) -> None:
        """Handle add item."""
        self.add_items([item])

    def add_items(self, items: list[LibraryItem]) -> None:
        """Add a batch of items after confirming every ID is unique."""
        item_ids = [item.item_id for item in items]

        # Validate the full batch before updating storage to avoid a partial
        # import if an item ID appears twice or already exists.
        if len(item_ids) != len(set(item_ids)) or any(
            item_id in self.__items for item_id in item_ids
        ):
            raise ValueError("Item already exists")

        self.__items.update({item.item_id: item for item in items})

    def get_item(self, item_id: str) -> LibraryItem | None:
        """Return item."""
        try:
            return self.__items.get(normalize_identifier("Item ID", "BK", item_id))
        # Keep expected failures in this operation recoverable.
        except ValueError:
            return None

    def get_all_items(self) -> list[LibraryItem]:
        """Return all items."""
        return list(self.__items.values())

    def filter_items(
        self, item_type: str | None = None, keyword: str | None = None
    ) -> list[LibraryItem]:
        """Return items matching an optional type and title or author keyword."""
        if item_type is not None:
            item_type = self.normalize_item_type(item_type)

        if keyword is not None:
            if not isinstance(keyword, str) or not keyword.strip():
                raise ValueError("Keyword cannot be empty")
            keyword = keyword.strip().casefold()

        return [
            item
            for item in self.__items.values()
            if (item_type is None or item.item_type.casefold() == item_type.casefold())
            and (
                keyword is None
                or keyword in item.name.casefold()
                or keyword in (item.author or "").casefold()
            )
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
        """Return one insertion-ordered page of library items."""
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("Offset must be a non-negative integer")

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer")

        return list(self.__items.values())[offset : offset + limit]

# Source: services/member/member_service.py



class MemberService:
    """Store and query the in-memory member collection."""
    def __init__(self):
        """Initialize this object."""
        self.__members: dict[str, LibraryMember] = {}

    def register(self, member: LibraryMember) -> None:
        """Handle register."""
        self.register_members([member])

    def register_members(self, members: list[LibraryMember]) -> None:
        """Handle register members."""
        member_ids = [member.member_id for member in members]

        # Validate the complete batch first so importing one duplicate cannot
        # leave only part of a CSV member list registered.
        if len(member_ids) != len(set(member_ids)) or any(
            member_id in self.__members for member_id in member_ids
        ):
            raise ValueError("Member already exists")

        self.__members.update({member.member_id: member for member in members})

    def get_member(self, member_id: str) -> LibraryMember | None:
        """Return member."""
        try:
            return self.__members.get(
                normalize_identifier("Member ID", "Tor", member_id)
            )
        # Keep expected failures in this operation recoverable.
        except ValueError:
            return None

    def get_all_members(self) -> list[LibraryMember]:
        """Return all members."""
        return list(self.__members.values())

    def get_members(self, offset: int, limit: int) -> list[LibraryMember]:
        """Return members."""
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("Offset must be a non-negative integer")

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer")

        return list(self.__members.values())[offset : offset + limit]

# Source: services/loan/loan_service.py

from datetime import datetime, timedelta



class LoanService:
    """Create, return, and query the in-memory loan collection."""
    def __init__(
        self, library_service: LibraryService, member_service: MemberService
    ) -> None:
        """Initialize this object."""
        self.__library_service = library_service
        self.__member_service = member_service
        self.__loans: dict[str, Loan] = {}

    def create_loan(
        self,
        member: LibraryMember | str,
        item: LibraryItem | str,
        borrowed_at: datetime | None = None,
    ) -> Loan:
        """Handle create loan."""
        return self.create_loans(member, [item], borrowed_at)[0]

    def create_loans(
        self,
        member: LibraryMember | str,
        items: list[LibraryItem | str],
        borrowed_at: datetime | None = None,
    ) -> list[Loan]:
        """Handle create loans."""
        library_member = self.resolve_member(member)
        library_items = [self.resolve_item(item) for item in items]

        if not library_items:
            raise ValueError("Choose at least one item")

        item_ids = [item.item_id for item in library_items]

        if len(item_ids) != len(set(item_ids)):
            raise ValueError("Choose each item only once")

        # Check the complete requested batch before creating any Loan objects,
        # so a member cannot receive a partial borrow transaction.
        if len(library_items) > self.available_item_slots(library_member):
            raise ValueError("Member has reached their borrowing limit")

        # The item flag is quick to read, while active loans are the durable
        # record. Checking both prevents duplicate loans from inconsistent CSV.
        if any(
            not item.is_available
            or self.get_active_loans(item_id=item.item_id)
            for item in library_items
        ):
            raise ValueError("Item is not available")

        if borrowed_at is not None and not isinstance(borrowed_at, datetime):
            raise ValueError("Borrow date must be a timestamp")

        borrow_date = borrowed_at or datetime.now()
        loans = []

        for library_item in library_items:
            loan = Loan(
                loan_id=self.next_loan_id(),
                member_id=library_member.member_id,
                item_id=library_item.item_id,
                borrow_date=borrow_date,
                due_date=borrow_date + timedelta(days=library_member.loan_period()),
            )
            self.__loans[loan.loan_id] = loan
            library_item.is_available = False
            loans.append(loan)

        return loans

    def next_loan_id(self) -> str:
        """Handle next loan id."""
        number = 1

        # Search from the first gap rather than using the number of loans, as
        # historical imports can contain non-sequential loan IDs.
        while f"LN{number:03}" in self.__loans:
            number += 1

        return f"LN{number:03}"

    def get_loan(self, loan_id: str) -> Loan | None:
        """Return loan."""
        try:
            return self.__loans.get(normalize_identifier("Loan ID", "LN", loan_id))
        # Keep expected failures in this operation recoverable.
        except ValueError:
            return None

    def get_all_loans(self) -> list[Loan]:
        """Return all loans."""
        return list(self.__loans.values())

    def add_loans(self, loans: list[Loan]) -> None:
        """Handle add loans."""
        loan_ids = [loan.loan_id for loan in loans]

        if len(loan_ids) != len(set(loan_ids)) or any(
            loan_id in self.__loans for loan_id in loan_ids
        ):
            raise ValueError("Loan already exists")

        active_item_ids = [
            loan.item_id for loan in loans if loan.return_date is None
        ]

        # Only active loans reserve an item. Returned historical loans may
        # legitimately share an item ID with a later loan.
        if len(active_item_ids) != len(set(active_item_ids)) or any(
            self.get_active_loans(item_id=item_id) for item_id in active_item_ids
        ):
            raise ValueError("Item already has an active loan")

        for loan in loans:
            self.resolve_member(loan.member_id)
            self.resolve_item(loan.item_id)

        # All references were validated above, so this single update prevents
        # an invalid batch from being partially added.
        self.__loans.update({loan.loan_id: loan for loan in loans})

        for item_id in active_item_ids:
            self.resolve_item(item_id).is_available = False

    def get_active_loans(
        self, member_id: str | None = None, item_id: str | None = None
    ) -> list[Loan]:
        """Return active loans."""
        try:
            if member_id is not None:
                member_id = normalize_identifier("Member ID", "Tor", member_id)

            if item_id is not None:
                item_id = normalize_identifier("Item ID", "BK", item_id)
        # Keep expected failures in this operation recoverable.
        except ValueError:
            return []

        return [
            loan
            for loan in self.__loans.values()
            if loan.return_date is None
            and (member_id is None or loan.member_id == member_id)
            and (item_id is None or loan.item_id == item_id)
        ]

    def get_overdue_loans(self) -> list[Loan]:
        """Return overdue loans."""
        return [loan for loan in self.get_active_loans() if loan.is_overdue()]

    def get_loans_for_member(self, member: LibraryMember | str) -> list[Loan]:
        """Return loans for member."""
        library_member = self.resolve_member(member)
        return [
            loan
            for loan in self.__loans.values()
            if loan.member_id == library_member.member_id
        ]

    def available_item_slots(self, member: LibraryMember | str) -> int:
        """Handle available item slots."""
        library_member = self.resolve_member(member)
        active_loans = sum(
            loan.member_id == library_member.member_id and loan.return_date is None
            for loan in self.__loans.values()
        )
        return library_member.borrowing_limit() - active_loans

    def return_loan(self, loan: Loan | str) -> Loan:
        """Handle return loan."""
        return self.return_loans([loan])[0]

    def return_loans(self, loans: list[Loan | str]) -> list[Loan]:
        """Handle return loans."""
        library_loans = [self.resolve_loan(loan) for loan in loans]

        if not library_loans:
            raise ValueError("Choose at least one loan")

        loan_ids = [loan.loan_id for loan in library_loans]

        if len(loan_ids) != len(set(loan_ids)):
            raise ValueError("Choose each loan only once")

        # Do not overwrite the original return timestamp by returning the same
        # loan twice; it is part of the system's loan history.
        if any(loan.return_date is not None for loan in library_loans):
            raise ValueError("Loan has already been returned")

        library_items = [self.resolve_item(loan.item_id) for loan in library_loans]
        returned_at = datetime.now()

        for loan, item in zip(library_loans, library_items):
            loan.return_date = returned_at
            item.is_available = True

        return library_loans

    def resolve_loan(self, loan: Loan | str) -> Loan:
        """Handle resolve loan."""
        if isinstance(loan, Loan):
            loan = loan.loan_id

        if isinstance(loan, str):
            library_loan = self.get_loan(loan)
            if library_loan is not None:
                return library_loan

        raise ValueError("Loan not found")

    def resolve_member(self, member: LibraryMember | str) -> LibraryMember:
        """Handle resolve member."""
        if isinstance(member, LibraryMember):
            member = member.member_id

        if isinstance(member, str):
            registered_member = self.__member_service.get_member(member)
            if registered_member is not None:
                return registered_member

        raise ValueError("Member not found")

    def resolve_item(self, item: LibraryItem | str) -> LibraryItem:
        """Handle resolve item."""
        if isinstance(item, LibraryItem):
            item = item.item_id

        if isinstance(item, str):
            library_item = self.__library_service.get_item(item)
            if library_item is not None:
                return library_item

        raise ValueError("Item not found")

# Source: services/csv_repository.py

"""Save library data to the CSV files used by the application."""

import csv
from pathlib import Path



DATE_FORMAT = "%d/%m/%Y"
DATE_TIME_FORMAT = "%d/%m/%Y %H:%M"
DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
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

# Source: services/data_loader.py

"""Load the library's initial state from its CSV data files."""

import csv
from datetime import datetime
from pathlib import Path



DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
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

# Source: services/report_service.py

"""CSV analytics and chart creation for the console application."""


import os
from pathlib import Path

PROJECT_DIRECTORY = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_DIRECTORY / ".matplotlib"))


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

# Source: ui/prompts.py

"""Shared terminal prompts and feedback messages."""

import sys
from re import sub
from time import sleep


RECORD_DELAY = 0.08

try:
    import termios
    import tty
# Keep expected failures in this operation recoverable.
except ModuleNotFoundError:
    termios = None
    tty = None

try:
    import msvcrt
# Keep expected failures in this operation recoverable.
except ModuleNotFoundError:
    msvcrt = None

def clear_screen() -> None:
    """Clear the terminal and position the cursor at the upper-left corner."""
    # 2J clears the visible screen; 3J also clears scrollback in terminals
    # such as macOS Terminal and iTerm, so prior menus cannot be scrolled to.
    print("\033[3J\033[2J\033[H", end="")


def show_lines(lines: list[str]) -> None:
    """Print a static group of lines."""
    for line in lines:
        print(line)


def show_table(
    headers: list[str],
    descriptions: list[dict[str, str]],
    delay: float = RECORD_DELAY,
) -> None:
    """Render model descriptions as a fixed-width terminal table."""
    rows = [[description[header] for header in headers] for description in descriptions]
    widths = [
        max(len(remove_ansi(header)), *(len(remove_ansi(row[index])) for row in rows))
        for index, header in enumerate(headers)
    ]

    def divider() -> str:
        """Handle divider."""
        return "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def row(values: list[str]) -> str:
        """Handle row."""
        return "|" + "|".join(
            f" {value}{' ' * (widths[index] - len(remove_ansi(value)))} "
            for index, value in enumerate(values)
        ) + "|"

    print(divider())
    print(row(headers))
    print(divider())

    for index, values in enumerate(rows):
        print(row(values))
        if index < len(rows) - 1:
            sleep(delay)

    print(divider())


def remove_ansi(value: str) -> str:
    """Exclude colour escape codes when calculating terminal column widths."""
    return sub(r"\x1b\[[0-9;]*m", "", value)


def show_header(title: str, subtitle: str = ""):
    """Print a section heading with an optional description."""
    # Each menu loop calls show_header before displaying a new state. Clearing
    # here keeps navigation on one stable terminal screen instead of scrolling.
    clear_screen()
    print(f"\n{BOLD}{title}{RESET}")

    if subtitle:
        print(f"{GRAY}{subtitle}{RESET}")

    print(f"{GRAY}{'=' * 44}{RESET}")


def ask(
    label: str,
    hint: str = "",
    allow_previous: bool = False,
    initial_value: str = "",
) -> str | None:
    """Prompt for a value and optionally let Left Arrow return to the prior field."""
    print(f"\n{CYAN}{BOLD}{label}{RESET}")

    if hint:
        print(f"{GRAY}{hint}{RESET}")

    print(f"{GREEN}>{RESET} ", end="", flush=True)

    if not allow_previous:
        return input().strip()

    if msvcrt is not None:
        return read_windows_form_value(initial_value)

    if not sys.stdin.isatty():
        return input().strip()

    return read_form_value(initial_value)


def read_form_value(initial_value: str) -> str | None:
    """Read a form value while interpreting Left Arrow as previous-field navigation."""
    if termios is None or tty is None:
        return input().strip()

    file_descriptor = sys.stdin.fileno()
    previous_settings = termios.tcgetattr(file_descriptor)
    value = list(initial_value)
    print(initial_value, end="", flush=True)

    try:
        tty.setraw(file_descriptor)

        while True:
            character = sys.stdin.read(1)

            if character in ("\r", "\n"):
                print()
                return "".join(value).strip()

            if character in ("\x7f", "\b"):
                if value:
                    value.pop()
                    print("\b \b", end="", flush=True)
                continue

            if character == "\x1b":
                # Arrow keys arrive as an ANSI escape sequence. Left Arrow is
                # ESC [ D, which is reserved here for previous-field movement.
                if sys.stdin.read(2) == "[D":
                    print()
                    return None
                continue

            if character.isprintable():
                value.append(character)
                print(character, end="", flush=True)
    finally:
        termios.tcsetattr(file_descriptor, termios.TCSADRAIN, previous_settings)


def read_windows_form_value(initial_value: str) -> str | None:
    """Read a form value from the Windows console, including Left Arrow input."""
    if msvcrt is None:
        return input().strip()

    value = list(initial_value)
    print(initial_value, end="", flush=True)

    while True:
        character = msvcrt.getwch()

        if character in ("\r", "\n"):
            print()
            return "".join(value).strip()

        if character in ("\x7f", "\b"):
            if value:
                value.pop()
                print("\b \b", end="", flush=True)
            continue

        if character in ("\x00", "\xe0") and msvcrt.getwch() == "K":
            print()
            return None

        if character.isprintable():
            value.append(character)
            print(character, end="", flush=True)


def wait_for_acknowledgement() -> None:
    """Keep an alert visible until the user has had a chance to read it."""
    # Some IDE terminals do not report isatty() consistently. Always waiting
    # here prevents the menu redraw from hiding a successful or failed action.
    input(f"\n{GRAY}Press Enter to continue.{RESET}")


def show_error(message: str):
    """Display an error and wait before the next screen can redraw."""
    print(f"\n{RED}Error: {message}{RESET}")
    wait_for_acknowledgement()


def show_success(message: str):
    """Display a success confirmation and wait before the next screen redraws."""
    print(f"\n{GREEN}{message}{RESET}")
    wait_for_acknowledgement()

# Source: ui/start_menu.py

"""Main navigation screen for the library management system."""



def show_start_menu() -> int:
    """Show available actions and return the selected menu number."""
    while True:
        show_header(
            "Library Management System", "Manage your members, items, and loans."
        )

        options = [
            ("1", "Borrow Item"),
            ("2", "Register Member"),
            ("3", "Show All Members"),
            ("4", "Add Item"),
            ("5", "Show All Items"),
            ("6", "Loan List"),
            ("7", "CSV Analytics Report"),
            ("8", "Filter / Search"),
        ]

        show_lines(
            [f"{CYAN}{number}.{RESET} {label}" for number, label in options]
            + ["-" * 44, "0. Quit"]
        )

        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip()

        if choice in ("0", "1", "2", "3", "4", "5", "6", "7", "8"):
            return int(choice)

        print(f"\n{RED}Error: Invalid option. Please try again.{RESET}")

# Source: ui/quit.py

"""Farewell screen displayed when the user exits the application."""



def show_quit_menu() -> None:
    """Show the closing message."""
    show_header("Goodbye!")
    print("Thanks for using the library system.")

# Source: ui/register_menu.py

from datetime import date



def validate_member_input(index: int, value: str) -> str | None:
    """Return a validation error for one member form field."""
    if index == 0 and not value:
        return "Name cannot be empty."
    if index == 1 and not check_date_validity(value, max_date=date.today()):
        return "Enter a valid date of birth in DD/MM/YYYY."
    if index == 2 and "@" not in value:
        return "Enter a valid email address."
    if index == 3 and not value:
        return "Phone cannot be empty."
    if index == 4:
        try:
            normalize_identifier("Member ID", "Tor", value)
        # Keep expected failures in this operation recoverable.
        except ValueError:
            return "Enter a member ID such as Tor001."
    if index == 5 and value not in ("1", "2"):
        return "Choose 1 for Normal or 2 for Premium."
    return None


def collect_member() -> LibraryMember | None:
    """Collect one validated member from the interactive form."""
    fields = [
        ("Full Name", ""),
        ("Date of Birth", "DD/MM/YYYY"),
        ("Email Address", ""),
        ("Phone Number", ""),
        ("Member ID", "Example: Tor001"),
        ("Membership type", "1. Normal  2. Premium"),
    ]
    values: list[str] = []
    index = 0

    while index < len(fields):
        label, hint = fields[index]
        allow_previous = index > 0
        if allow_previous:
            hint = f"{hint}  [← Previous field]".strip()
        # Keep accepted values in the input buffer when revisiting a field,
        # matching a form where users edit the prior value rather than retype.
        initial_value = values[index] if index < len(values) else ""
        value = ask(
            label,
            hint,
            allow_previous=allow_previous,
            initial_value=initial_value,
        )

        if value is None:
            # Moving back changes only the current position; earlier accepted
            # values are retained so the user edits one field at a time.
            if index == 0:
                return None
            index -= 1
            continue

        error = validate_member_input(index, value)
        if error:
            show_error(error)
            continue

        if index == len(values):
            values.append(value)
        else:
            values[index] = value
        index += 1

    member_type = {"1": NormalMember, "2": PremiumMember}[values[5]]
    return member_type(
        name=values[0],
        dob=values[1],
        email=values[2],
        phone=values[3],
        member_id=values[4],
        registered_at=date.today().strftime("%d/%m/%Y"),
    )


def show_register_menu(
    member_service: MemberService, repository: CsvRepository
) -> None:
    """Register a member and save the updated CSV state."""
    while True:
        show_header("Register a member", "Enter the member details below.")
        print("[Enter] Register member")
        print("[B] Back")

        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if choice == "b":
            return

        if choice:
            show_error("Press Enter to register or B to go back.")
            continue

        try:
            member = collect_member()
            if member is None:
                continue
            member_service.register(member)
            repository.save_members(member_service.get_all_members())
        # Keep expected failures in this operation recoverable.
        except (OSError, ValueError) as error:
            show_error(str(error))
        else:
            show_success("Member registered.")

# Source: ui/member_list.py



MEMBERS_PER_PAGE = 10


def show_member_list(member_service: MemberService) -> None:
    """Show registered members in manageable pages."""
    empty_state = [
        "No members registered yet.",
        "Register a member to view their details here.",
    ]
    offset = 0
    query = ""

    while True:
        all_members = member_service.get_all_members()

        if not all_members:
            show_header("Member list")
            show_lines(empty_state + ["\n[Enter] Back"])
            input(f"\n{GREEN}>{RESET} Press Enter to go back: ")
            return

        members = [
            member
            for member in all_members
            if query.casefold() in member.name.casefold()
        ]

        if not members:
            show_error(f'No members found with the name "{query}".')
            query = ""
            offset = 0
            continue

        page_members = members[offset : offset + MEMBERS_PER_PAGE]
        page = offset // MEMBERS_PER_PAGE + 1
        page_count = (len(members) - 1) // MEMBERS_PER_PAGE + 1
        has_previous = offset > 0
        has_next = offset + len(page_members) < len(members)
        controls = ["[P]  Previous"] if has_previous else []

        if has_next:
            controls.append("[N]  Next")

        controls.append("[S]  Search by name")

        if query:
            controls.append("[A]  Show all members")

        controls.append("[Enter]  Back")
        heading = f"Member list · Page {page} of {page_count}"

        if query:
            heading = f'{heading} · Search: "{query}"'

        show_header(heading)

        show_table(
            ["Member ID", "Name", "Type", "Email", "Phone", "Registered"],
            [member.describe() for member in page_members],
        )

        show_lines(controls)
        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if choice == "s":
            query = input(f"{GREEN}>{RESET} Member name: ").strip()
            offset = 0
            continue

        if choice == "a" and query:
            query = ""
            offset = 0
            continue

        if not choice or choice == "b":
            return

        if choice == "p" and has_previous:
            offset -= MEMBERS_PER_PAGE
            continue

        if choice == "n" and has_next:
            offset += MEMBERS_PER_PAGE
            continue

        show_error("Choose one of the listed options.")

# Source: ui/add_item_menu.py



def validate_item_input(index: int, value: str) -> str | None:
    """Return a validation error for one item form field."""
    labels = ("Item ID", "Name", "Item type")
    if index < len(labels) and not value:
        return f"{labels[index]} cannot be empty."
    return None


def collect_item() -> LibraryItem | None:
    """Collect one validated item from the interactive form."""
    fields = [
        ("Item ID", "Example: BK001"),
        ("Name", ""),
        ("Item type", "Example: Book"),
        ("Author", "Optional"),
    ]
    values: list[str] = []
    index = 0

    while index < len(fields):
        label, hint = fields[index]
        initial_value = values[index] if index < len(values) else ""
        allow_previous = index > 0
        value = ask(
            label,
            f"{hint}  [← Previous field]".strip() if allow_previous else hint,
            allow_previous=allow_previous,
            initial_value=initial_value,
        )

        if value is None:
            # Keep prior values so Back edits only the immediately preceding
            # field rather than forcing users to enter the whole item again.
            if index == 0:
                return None
            index -= 1
            continue

        error = validate_item_input(index, value)
        if error:
            show_error(error)
            continue

        if index == len(values):
            values.append(value)
        else:
            values[index] = value
        index += 1

    return LibraryItem(
        item_id=values[0],
        name=values[1],
        item_type=values[2],
        author=values[3],
    )


def show_add_item_menu(library_service: LibraryService, repository: CsvRepository) -> None:
    """Add an item and save the updated CSV state."""
    while True:
        show_header("Add an item", "Enter the item details below.")
        print("[Enter] Add item")
        print("[B] Back")

        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if choice == "b":
            return

        if choice:
            show_error("Press Enter to add an item or B to go back.")
            continue

        try:
            item = collect_item()
            if item is None:
                continue
            library_service.add_item(item)
            repository.save_items(library_service.get_all_items())
        # Keep expected failures in this operation recoverable.
        except (OSError, ValueError) as error:
            show_error(str(error))
        else:
            show_success("Item added.")

# Source: ui/item_list.py


ITEMS_PER_PAGE = 10


def show_item_list(library_service: LibraryService) -> None:
    """Show library items in manageable pages."""
    empty_state = [
        "No items added yet.",
        "Add an item to view its details here.",
    ]
    offset = 0
    query = ""

    while True:
        all_items = library_service.get_all_items()

        if not all_items:
            show_header("Item list")
            show_lines(empty_state + ["\n[Enter] Back"])
            input(f"\n{GREEN}>{RESET} Press Enter to go back: ")
            return

        items = [
            item for item in all_items if query.casefold() in item.name.casefold()
        ]

        if not items:
            show_error(f'No items found with the name "{query}".')
            query = ""
            offset = 0
            continue

        page_items = items[offset : offset + ITEMS_PER_PAGE]
        page = offset // ITEMS_PER_PAGE + 1
        page_count = (len(items) - 1) // ITEMS_PER_PAGE + 1
        has_previous = offset > 0
        has_next = offset + len(page_items) < len(items)
        controls = ["[P]  Previous"] if has_previous else []

        if has_next:
            controls.append("[N]  Next")

        controls.append("[S]  Search by name")

        if query:
            controls.append("[A]  Show all items")

        controls.append("[Enter]  Back")
        heading = f"Item list · Page {page} of {page_count}"

        if query:
            heading = f'{heading} · Search: "{query}"'

        show_header(heading)

        show_table(
            ["Item ID", "Name", "Type", "Author", "Status"],
            [item.describe() for item in page_items],
        )

        show_lines(controls)
        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if choice == "s":
            query = input(f"{GREEN}>{RESET} Item name: ").strip()
            offset = 0
            continue

        if choice == "a" and query:
            query = ""
            offset = 0
            continue

        if not choice or choice == "b":
            return

        if choice == "p" and has_previous:
            offset -= ITEMS_PER_PAGE
            continue

        if choice == "n" and has_next:
            offset += ITEMS_PER_PAGE
            continue

        show_error("Choose one of the listed options.")

# Source: ui/borrow_menu.py



RECORDS_PER_PAGE = 10


def show_borrow_menu(
    loan_service: LoanService,
    member_service: MemberService,
    library_service: LibraryService,
    repository: CsvRepository,
) -> None:
    """Select a member and items, then create persisted loans."""
    member = select_member(member_service)

    if member is None:
        return

    item_ids = select_items(loan_service, member, library_service)

    if not item_ids:
        return

    try:
        loans = loan_service.create_loans(member.member_id, item_ids)
        repository.save_loan_state(
            loan_service.get_all_loans(), library_service.get_all_items()
        )
    # Keep expected failures in this operation recoverable.
    except (OSError, ValueError) as error:
        show_error(str(error))
        return

    show_success(f"Borrowed {len(loans)} item(s) for {member.name}.")


def select_member(member_service: MemberService) -> LibraryMember | None:
    """Select a registered member from the paginated list."""
    offset = 0

    while True:
        total_members = len(member_service.get_all_members())

        if total_members == 0:
            show_error("No members are registered. Register a member first.")
            return None

        members = member_service.get_members(offset, RECORDS_PER_PAGE)
        page = offset // RECORDS_PER_PAGE + 1
        page_count = (total_members - 1) // RECORDS_PER_PAGE + 1
        has_previous = offset > 0
        has_next = offset + len(members) < total_members
        controls = ["[P]  Previous"] if has_previous else []

        if has_next:
            controls.append("[N]  Next")

        controls.append("[B]  Back")
        show_header(f"Select member · Page {page} of {page_count}")

        show_table(
            ["Member ID", "Name", "Type", "Email", "Phone", "Registered"],
            [member.describe() for member in members],
        )

        show_lines(controls)

        while True:
            choice = input(
                f"\n{GREEN}>{RESET} Enter a member ID or select an option: "
            ).strip()
            member = member_service.get_member(choice)

            if member is not None:
                return member

            choice = choice.lower()

            if choice == "b":
                return None

            if choice == "p" and has_previous:
                offset -= RECORDS_PER_PAGE
                break

            if choice == "n" and has_next:
                offset += RECORDS_PER_PAGE
                break

            # Stay in this prompt loop after an error. The current page remains
            # visible, and it redraws only after a page change.
            show_error("Enter a member ID from the list or choose a listed option.")


def select_items(
    loan_service: LoanService,
    member: LibraryMember,
    library_service: LibraryService,
) -> list[str]:
    """Select the available items a member will borrow."""
    selected_item_ids: list[str] = []
    offset = 0
    slots = loan_service.available_item_slots(member)

    if slots == 0:
        show_error(f"{member.name} has reached their borrowing limit.")
        return []

    while True:
        items = library_service.get_all_items()

        if not items:
            show_error("No items have been added yet.")
            return []

        page_items = items[offset : offset + RECORDS_PER_PAGE]
        page = offset // RECORDS_PER_PAGE + 1
        page_count = (len(items) - 1) // RECORDS_PER_PAGE + 1
        has_previous = offset > 0
        has_next = offset + len(page_items) < len(items)
        controls = ["[P]  Previous"] if has_previous else []

        if has_next:
            controls.append("[N]  Next")

        if selected_item_ids:
            controls.append("[C]  Confirm")

        controls.append("[B]  Cancel")
        heading = (
            f"Select items for {member.name} · "
            f"{len(selected_item_ids)} of {slots} selected · "
            f"Page {page} of {page_count}"
        )
        show_header(heading)

        show_table(
            ["Item ID", "Name", "Type", "Author", "Status"],
            [
                item.describe(selected=item.item_id in selected_item_ids)
                for item in page_items
            ],
        )

        if selected_item_ids:
            selected_items = [
                library_service.get_item(item_id) for item_id in selected_item_ids
            ]
            show_lines(
                [
                    f"\n{GREEN}Current selection:{RESET}",
                    *[
                        f"• {item.item_id} — {item.name}"
                        for item in selected_items
                        if item is not None
                    ],
                    "Press C to confirm these loans.",
                ]
            )

        show_lines(controls)

        while True:
            choice = input(
                f"\n{GREEN}>{RESET} Enter an item ID or select an option: "
            ).strip()

            if choice.lower() == "b":
                return []

            if choice.lower() == "c" and selected_item_ids:
                return selected_item_ids

            if choice.lower() == "p" and has_previous:
                offset -= RECORDS_PER_PAGE
                break

            if choice.lower() == "n" and has_next:
                offset += RECORDS_PER_PAGE
                break

            if choice in selected_item_ids:
                show_error("That item is already selected.")
                continue

            item = library_service.get_item(choice)

            if item is None or not item.is_available:
                show_error(
                    "Enter an available item ID from the list or choose an option."
                )
                continue

            # Enforce the member's remaining capacity while selecting, before
            # returning to the outer loop to refresh the selection display.
            if len(selected_item_ids) == slots:
                show_error(f"You can select up to {slots} item(s) for this member.")
                continue

            selected_item_ids.append(item.item_id)
            break

# Source: ui/loan_list.py



LOANS_PER_PAGE = 10


def show_loan_list_menu(
    loan_service: LoanService,
    member_service: MemberService,
    library_service: LibraryService,
    repository: CsvRepository,
) -> None:
    """Display loan list menu."""
    while True:
        show_header("Loan list")
        show_lines(
            [
                "1. All loans",
                "2. Loans for a member",
                "3. Return loans",
                "4. Overdue items",
                "-" * 44,
                "B. Back",
            ]
        )
        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if choice == "b":
            return

        if choice == "1":
            show_loans("All loans", loan_service.get_all_loans())
            continue

        if choice == "2":
            member = select_member(member_service)

            if member is not None:
                show_member_loans(loan_service, member)

            continue

        if choice == "3":
            show_return_loans(loan_service, library_service, repository)
            continue

        if choice == "4":
            show_overdue_loans(loan_service)
            continue

        show_error("Choose 1, 2, 3, or 4, or B to go back.")


def show_member_loans(loan_service: LoanService, member: LibraryMember) -> None:
    """Display member loans."""
    show_loans(
        f"Loans for {member.name}",
        loan_service.get_loans_for_member(member),
    )


def show_overdue_loans(loan_service: LoanService) -> None:
    """Display overdue loans."""
    loans = loan_service.get_overdue_loans()

    if not loans:
        show_empty_loans(
            "Overdue items",
            "No overdue loans.",
            "All active loans are within their due date.",
        )
        return

    show_loans("Overdue items", loans)


def show_return_loans(
    loan_service: LoanService,
    library_service: LibraryService,
    repository: CsvRepository,
) -> None:
    """Display return loans."""
    offset = 0
    selected_loan_ids: list[str] = []
    search_field: str | None = None
    search_value: str | None = None

    while True:
        loans = active_loans(loan_service, search_field, search_value)

        if not loans:
            if search_value is None:
                show_error("No loans are currently awaiting return.")
                return

            show_error("No active loans match that search.")
            search_field = None
            search_value = None
            continue

        page_loans = loans[offset : offset + LOANS_PER_PAGE]
        page = offset // LOANS_PER_PAGE + 1
        page_count = (len(loans) - 1) // LOANS_PER_PAGE + 1
        has_previous = offset > 0
        has_next = offset + len(page_loans) < len(loans)
        controls = ["[P]  Previous"] if has_previous else []

        if has_next:
            controls.append("[N]  Next")

        controls.append("[S]  Search")

        if search_value is not None:
            controls.append("[A]  Show all active loans")

        if selected_loan_ids:
            controls.append("[C]  Confirm returns")

        controls.append("[B]  Back")
        heading = f"Return loans · {len(selected_loan_ids)} selected · Page {page} of {page_count}"
        show_header(heading)

        show_table(
            ["Loan ID", "Member ID", "Item ID", "Borrowed", "Due", "Returned"],
            [loan.describe() for loan in page_loans],
        )

        if selected_loan_ids:
            print(f"\nSelected: {', '.join(selected_loan_ids)}")

        show_lines(controls)
        choice = input(
            f"\n{GREEN}>{RESET} Enter a loan ID or select an option: "
        ).strip()
        command = choice.lower()

        if command == "s":
            search_field, search_value = choose_search()
            offset = 0
            continue

        if command == "a" and search_value is not None:
            search_field = None
            search_value = None
            offset = 0
            continue

        # Return the chosen loans as one batch so their item availability is
        # saved together after the service confirms every selection is valid.
        if command == "c" and selected_loan_ids:
            try:
                returned_loans = loan_service.return_loans(selected_loan_ids)
                repository.save_loan_state(
                    loan_service.get_all_loans(), library_service.get_all_items()
                )
            # Keep expected failures in this operation recoverable.
            except (OSError, ValueError) as error:
                show_error(str(error))
                return

            show_success(f"Returned {len(returned_loans)} loan(s).")
            return

        if command == "b":
            return

        if command == "p" and has_previous:
            offset -= LOANS_PER_PAGE
            continue

        if command == "n" and has_next:
            offset += LOANS_PER_PAGE
            continue

        loan = loan_service.get_loan(choice)

        if (
            loan is None
            or loan.return_date is not None
            or loan.loan_id not in {active_loan.loan_id for active_loan in loans}
        ):
            show_error("Enter an active loan ID from the list or choose an option.")
            continue

        if loan.loan_id in selected_loan_ids:
            show_error("That loan is already selected.")
            continue

        selected_loan_ids.append(loan.loan_id)


def active_loans(
    loan_service: LoanService, search_field: str | None, search_value: str | None
) -> list[Loan]:
    """Handle active loans."""
    if search_field == "member":
        return loan_service.get_active_loans(member_id=search_value)

    if search_field == "item":
        return loan_service.get_active_loans(item_id=search_value)

    return loan_service.get_active_loans()


def choose_search() -> tuple[str | None, str | None]:
    """Handle choose search."""
    while True:
        choice = input(
            f"\n{GREEN}>{RESET} Search by [M]ember ID, [I]tem ID, or [B]ack: "
        ).strip().lower()

        if choice == "b":
            return None, None

        if choice == "m":
            return "member", input(f"{GREEN}>{RESET} Member ID: ").strip()

        if choice == "i":
            return "item", input(f"{GREEN}>{RESET} Item ID: ").strip()

        show_error("Choose M for member ID or I for item ID.")


def show_loans(title: str, loans: list[Loan]) -> None:
    """Display loans."""
    if not loans:
        show_empty_loans(title, "No loans yet.", "Borrow an item to create a loan.")
        return

    offset = 0

    while True:
        page_loans = loans[offset : offset + LOANS_PER_PAGE]
        page = offset // LOANS_PER_PAGE + 1
        page_count = (len(loans) - 1) // LOANS_PER_PAGE + 1
        has_previous = offset > 0
        has_next = offset + len(page_loans) < len(loans)
        controls = ["[P]  Previous"] if has_previous else []

        if has_next:
            controls.append("[N]  Next")

        controls.append("[Enter]  Back")
        show_header(f"{title} · Page {page} of {page_count}")

        show_table(
            ["Loan ID", "Member ID", "Item ID", "Borrowed", "Due", "Returned"],
            [loan.describe() for loan in page_loans],
        )

        show_lines(controls)
        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if not choice or choice == "b":
            return

        if choice == "p" and has_previous:
            offset -= LOANS_PER_PAGE
            continue

        if choice == "n" and has_next:
            offset += LOANS_PER_PAGE
            continue

        show_error("Choose one of the listed options.")


def show_empty_loans(title: str, message: str, help_text: str) -> None:
    """Display empty loans."""
    show_header(title)
    print(message)
    print(help_text)
    print("\n[Enter] Back")
    input(f"\n{GREEN}>{RESET} Press Enter to go back: ")

# Source: ui/report_menu.py



def show_report_menu(report_service: ReportService) -> None:
    """Display report menu."""
    try:
        reports, chart_path = report_service.create_summary()
    # Keep expected failures in this operation recoverable.
    except ValueError as error:
        show_error(str(error))
        return

    show_header("CSV analytics")

    if not reports:
        print("No item and loan records are available for a report yet.")
        wait_for_acknowledgement()
        return

    labels = {
        "Loans per category": "Category",
        "Loans per member": "Member ID",
        "Most borrowed items": "Item",
        "Loan status": "Status",
    }

    for title, counts in reports.items():
        print(f"\n{title}")

        rows = []
        for label, count in counts.items():
            if isinstance(label, tuple):
                label = " — ".join(label)
            rows.append({labels[title]: str(label), "Loans": str(count)})

        # Pandas produces each grouped Series; this renderer turns its values
        # into a readable terminal table without changing the calculations.
        show_table([labels[title], "Loans"], rows, delay=0)

    if chart_path is not None:
        print(f"\nChart saved to: {chart_path}")

    # The next main-menu redraw clears the terminal, so keep the generated
    # report visible until the user confirms they have finished reading it.
    wait_for_acknowledgement()

# Source: ui/filter_menu.py



def show_filter_menu(
    library_service: LibraryService, loan_service: LoanService
) -> None:
    """Show the item and loan filter options."""
    while True:
        show_header("Filter / search")
        show_lines(
            [
                "1. Loans for a member",
                "2. Items by type",
                "3. Search items by keyword",
                "-" * 44,
                "B. Back",
            ]
        )
        choice = input(f"\n{GREEN}>{RESET} Select an option: ").strip().lower()

        if choice == "b":
            return

        if choice == "1":
            show_member_loans(loan_service)
            continue

        if choice == "2":
            show_items_by_type(library_service)
            continue

        if choice == "3":
            show_items_by_keyword(library_service)
            continue

        show_error("Choose 1, 2, or 3, or B to go back.")


def show_member_loans(loan_service: LoanService) -> None:
    """Display member loans."""
    member_id = input(f"\n{GREEN}>{RESET} Member ID: ").strip()

    try:
        loans = loan_service.get_loans_for_member(member_id)
    # Keep expected failures in this operation recoverable.
    except ValueError as error:
        show_error(str(error))
        return

    show_records(
        "Loans for member",
        ["Loan ID", "Member ID", "Item ID", "Borrowed", "Due", "Returned"],
        [loan.describe() for loan in loans],
    )


def show_items_by_type(library_service: LibraryService) -> None:
    """Display items by type."""
    item_type = input(f"\n{GREEN}>{RESET} Item type (Book, Magazine, or DVD): ").strip()

    try:
        items = library_service.filter_items(item_type=item_type)
    # Keep expected failures in this operation recoverable.
    except ValueError as error:
        show_error(str(error))
        return

    show_records(
        f"Items · {library_service.normalize_item_type(item_type)}",
        ["Item ID", "Name", "Type", "Author", "Status"],
        [item.describe() for item in items],
    )


def show_items_by_keyword(library_service: LibraryService) -> None:
    """Display items by keyword."""
    keyword = input(f"\n{GREEN}>{RESET} Keyword: ").strip()

    try:
        items = library_service.filter_items(keyword=keyword)
    # Keep expected failures in this operation recoverable.
    except ValueError as error:
        show_error(str(error))
        return

    show_records(
        f'Items matching "{keyword}"',
        ["Item ID", "Name", "Type", "Author", "Status"],
        [item.describe() for item in items],
    )


def show_records(
    title: str, headers: list[str], records: list[dict[str, str]]
) -> None:
    """Show records in a table or a consistent empty state."""
    show_header(title)

    if records:
        show_table(headers, records)
    else:
        print("No records found.")

    input(f"\n{GREEN}>{RESET} Press Enter to go back: ")

# Source: main.py

"""Application entry point for the library management system."""



def Main():
    """Keep the main menu available until the user chooses to quit."""
    member_service = MemberService()
    library_service = LibraryService()
    loan_service = LoanService(library_service, member_service)
    repository = CsvRepository()

    try:
        load_data(library_service, member_service, loan_service)
    # Keep expected failures in this operation recoverable.
    except DataLoadError as error:
        show_error(str(error))
        return

    while True:
        option = show_start_menu()
        if option == 0:
            show_quit_menu()
            break
        if option == 1:
            show_borrow_menu(loan_service, member_service, library_service, repository)
        if option == 2:
            show_register_menu(member_service, repository)
        if option == 3:
            show_member_list(member_service)
        if option == 4:
            show_add_item_menu(library_service, repository)
        if option == 5:
            show_item_list(library_service)
        if option == 6:
            show_loan_list_menu(
                loan_service, member_service, library_service, repository
            )
        if option == 7:
            show_report_menu(ReportService())
        if option == 8:
            show_filter_menu(library_service, loan_service)



# Source: tests/test_services.py

import unittest
from datetime import datetime, timedelta



def create_member(member_id: str, member_type=NormalMember):
    """Handle create member."""
    return member_type(
        name="Test Member",
        dob="01/01/1990",
        email=f"{member_id}@example.com",
        phone="0400 000 000",
        member_id=member_id,
        registered_at="01/01/2026",
    )


class ServiceTests(unittest.TestCase):
    """Represent service tests."""
    def setUp(self):
        """Prepare the test fixture."""
        self.library = LibraryService()
        self.members = MemberService()
        self.normal_member = create_member("Tor001")
        self.premium_member = create_member("Tor002", PremiumMember)
        self.members.register_members([self.normal_member, self.premium_member])
        self.library.add_items(
            [
                LibraryItem("BK001", "One", "Book"),
                LibraryItem("BK002", "Two", "Book"),
                LibraryItem("BK003", "Three", "DVD"),
            ]
        )
        self.loans = LoanService(self.library, self.members)

    def test_borrow_sets_availability_and_normal_member_due_date(self):
        """Verify borrow sets availability and normal member due date."""
        borrowed_at = datetime(2026, 4, 1, 9, 30)

        loan = self.loans.create_loan("Tor001", "BK001", borrowed_at)

        self.assertEqual(loan.due_date, borrowed_at + timedelta(days=7))
        self.assertFalse(self.library.get_item("BK001").is_available)
        self.assertEqual(self.loans.available_item_slots("Tor001"), 4)

    def test_premium_member_has_fourteen_day_loan(self):
        """Verify premium member has fourteen day loan."""
        borrowed_at = datetime(2026, 4, 1, 9, 30)

        loan = self.loans.create_loan("Tor002", "BK001", borrowed_at)

        self.assertEqual(loan.due_date, borrowed_at + timedelta(days=14))

    def test_cannot_borrow_an_active_or_duplicate_item(self):
        """Verify cannot borrow an active or duplicate item."""
        self.loans.create_loan("Tor001", "BK001", datetime(2026, 4, 1))

        with self.assertRaisesRegex(ValueError, "Item is not available"):
            self.loans.create_loan("Tor002", "BK001", datetime(2026, 4, 2))

        with self.assertRaisesRegex(ValueError, "Choose each item only once"):
            self.loans.create_loans("Tor002", ["BK002", "BK002"])

    def test_return_makes_item_available_and_rejects_second_return(self):
        """Verify return makes item available and rejects second return."""
        loan = self.loans.create_loan("Tor001", "BK001", datetime(2026, 4, 1))

        returned_loan = self.loans.return_loan(loan)

        self.assertIsNotNone(returned_loan.return_date)
        self.assertTrue(self.library.get_item("BK001").is_available)
        with self.assertRaisesRegex(ValueError, "already been returned"):
            self.loans.return_loan(loan)

    def test_historical_duplicate_active_item_is_rejected(self):
        """Verify historical duplicate active item is rejected."""
        first = Loan(
            "LN001", "Tor001", "BK001", datetime(2026, 1, 1), datetime(2026, 1, 8)
        )
        duplicate = Loan(
            "LN002", "Tor002", "BK001", datetime(2026, 1, 2), datetime(2026, 1, 9)
        )
        self.loans.add_loans([first])

        with self.assertRaisesRegex(ValueError, "active loan"):
            self.loans.add_loans([duplicate])

    def test_duplicate_member_and_item_ids_are_rejected(self):
        """Verify duplicate member and item ids are rejected."""
        with self.assertRaisesRegex(ValueError, "Member already exists"):
            self.members.register(create_member("Tor001"))

        with self.assertRaisesRegex(ValueError, "Item already exists"):
            self.library.add_item(LibraryItem("BK001", "Duplicate", "Book"))

    def test_identifier_variants_use_one_canonical_id(self):
        """Verify identifier variants use one canonical id."""
        member = create_member("Tor-00001")
        item = LibraryItem("BK-01", "Variant", "Book")
        loan = Loan(
            "LN-1", "Tor-01", "BK-00001", datetime(2026, 1, 1), datetime(2026, 1, 8)
        )

        self.assertEqual(member.member_id, "Tor001")
        self.assertEqual(item.item_id, "BK001")
        self.assertEqual(loan.loan_id, "LN001")
        self.assertEqual(loan.member_id, "Tor001")
        self.assertEqual(loan.item_id, "BK001")
        self.assertEqual(create_member("Tor1000").member_id, "Tor1000")
        self.assertEqual(LibraryItem("BK1000", "Large", "Book").item_id, "BK1000")
        self.assertEqual(
            Loan(
                "LN1000",
                "Tor1000",
                "BK1000",
                datetime(2026, 1, 1),
                datetime(2026, 1, 8),
            ).loan_id,
            "LN1000",
        )
        self.assertEqual(self.members.get_member("Tor-1"), self.normal_member)
        self.assertEqual(self.library.get_item("BK-0001").item_id, "BK001")

        with self.assertRaisesRegex(ValueError, "Member already exists"):
            self.members.register(member)

    def test_loan_ids_continue_after_999(self):
        """Verify loan ids continue after 999."""
        self.loans.add_loans(
            [
                Loan(
                    "LN999",
                    "Tor001",
                    "BK001",
                    datetime(2026, 1, 1),
                    datetime(2026, 1, 8),
                    datetime(2026, 1, 5),
                )
            ]
        )

        self.assertEqual(self.loans.next_loan_id(), "LN001")

        for number in range(1, 999):
            self.loans.add_loans(
                [
                    Loan(
                        f"LN{number:03}",
                        "Tor001",
                        "BK001",
                        datetime(2026, 1, 1),
                        datetime(2026, 1, 8),
                        datetime(2026, 1, 5),
                    )
                ]
            )

        self.assertEqual(self.loans.next_loan_id(), "LN1000")

    def test_filter_items_by_type_ignores_case(self):
        """Verify filter items by type ignores case."""
        self.assertEqual(
            [item.item_id for item in self.library.filter_items(item_type="bOoK")],
            ["BK001", "BK002"],
        )

    def test_filter_items_by_keyword_matches_title_and_author(self):
        """Verify filter items by keyword matches title and author."""
        self.library.add_item(
            LibraryItem("BK004", "The Hobbit", "Book", "J.R.R. Tolkien")
        )

        self.assertEqual(
            [item.item_id for item in self.library.filter_items(keyword="TOLKIEN")],
            ["BK004"],
        )
        self.assertEqual(
            [item.item_id for item in self.library.filter_items(keyword="hobbit")],
            ["BK004"],
        )

    def test_get_loans_for_member_includes_active_and_returned_loans(self):
        """Verify get loans for member includes active and returned loans."""
        returned_loan = self.loans.create_loan("Tor001", "BK001", datetime(2026, 1, 1))
        self.loans.return_loan(returned_loan)
        active_loan = self.loans.create_loan("Tor001", "BK002", datetime(2026, 1, 2))

        self.assertEqual(
            self.loans.get_loans_for_member("Tor001"),
            [returned_loan, active_loan],
        )

    def test_get_loans_for_unknown_member_raises_an_error(self):
        """Verify get loans for unknown member raises an error."""
        with self.assertRaisesRegex(ValueError, "Member not found"):
            self.loans.get_loans_for_member("Tor999")

# Source: tests/test_library_csv.py

import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch



def member(member_id: str, member_type=NormalMember):
    """Handle member."""
    return member_type(
        name="Test Member",
        dob="01/01/1990",
        email=f"{member_id}@example.com",
        phone="0400 000 000",
        member_id=member_id,
        registered_at="01/01/2026",
    )


class LoanServiceTests(unittest.TestCase):
    """Represent loan service tests."""
    def setUp(self):
        """Prepare the test fixture."""
        self.library = LibraryService()
        self.members = MemberService()
        self.members.register(member("Tor001"))
        self.library.add_items(
            [
                LibraryItem("BK001", "One", "Book"),
                LibraryItem("BK002", "Two", "Book"),
                LibraryItem("BK003", "Three", "Book"),
            ]
        )
        self.loans = LoanService(self.library, self.members)

    def test_new_ids_do_not_overwrite_nonsequential_history(self):
        """Verify new ids do not overwrite nonsequential history."""
        historical = Loan(
            "LN002",
            "Tor001",
            "BK001",
            datetime(2026, 1, 1),
            datetime(2026, 1, 8),
            datetime(2026, 1, 5),
        )
        self.loans.add_loans([historical])

        new_loans = self.loans.create_loans("Tor001", ["BK002", "BK003"])

        self.assertEqual([loan.loan_id for loan in new_loans], ["LN001", "LN003"])
        self.assertIsNotNone(self.loans.get_loan("LN002"))
        self.assertEqual(len(self.loans.get_all_loans()), 3)

    def test_membership_limits_and_periods(self):
        """Verify membership limits and periods."""
        normal = member("Tor002", NormalMember)
        premium = member("Tor003", PremiumMember)
        self.assertEqual(normal.borrowing_limit(), 5)
        self.assertEqual(normal.loan_period(), 7)
        self.assertEqual(premium.borrowing_limit(), 7)
        self.assertEqual(premium.loan_period(), 14)

    def test_duplicate_historical_loan_ids_are_rejected(self):
        """Verify duplicate historical loan ids are rejected."""
        first = Loan(
            "LN001", "Tor001", "BK001", datetime(2026, 1, 1), datetime(2026, 1, 8)
        )
        duplicate = Loan(
            "LN001", "Tor001", "BK002", datetime(2026, 1, 2), datetime(2026, 1, 9)
        )
        self.loans.add_loans([first])

        with self.assertRaisesRegex(ValueError, "Loan already exists"):
            self.loans.add_loans([duplicate])


class CsvPersistenceTests(unittest.TestCase):
    """Represent csv persistence tests."""
    def setUp(self):
        """Prepare the test fixture."""
        self.directory = Path(tempfile.mkdtemp())
        self.repository = CsvRepository(self.directory)

    def write_csv(self, filename, headers, rows):
        """Handle write csv."""
        with (self.directory / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

    def test_saved_register_borrow_return_reload(self):
        """Verify saved register borrow return reload."""
        library = LibraryService()
        members = MemberService()
        loans = LoanService(library, members)
        registered_member = member("Tor001")
        item = LibraryItem("BK001", "One", "Book")
        members.register(registered_member)
        library.add_item(item)
        self.repository.save_members(members.get_all_members())
        self.repository.save_loan_state([], library.get_all_items())

        loan = loans.create_loan(registered_member, item, datetime(2026, 2, 1))
        self.repository.save_loan_state(
            loans.get_all_loans(), library.get_all_items()
        )
        loans.return_loan(loan)
        self.repository.save_loan_state(
            loans.get_all_loans(), library.get_all_items()
        )

        reloaded_library = LibraryService()
        reloaded_members = MemberService()
        reloaded_loans = LoanService(reloaded_library, reloaded_members)
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            load_data(reloaded_library, reloaded_members, reloaded_loans)

        self.assertIsNotNone(reloaded_members.get_member("Tor001"))
        self.assertTrue(reloaded_library.get_item("BK001").is_available)
        self.assertIsNotNone(reloaded_loans.get_loan("LN001").return_date)

    def test_legacy_identifier_variants_load_as_matching_relationships(self):
        """Verify legacy identifier variants load as matching relationships."""
        self.write_csv(
            "members.csv",
            [
                "membership_type",
                "name",
                "dob",
                "email",
                "phone",
                "member_id",
                "registered_at",
            ],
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
            ["item_id", "name", "item_type", "author", "is_available"],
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
            [
                "loan_id",
                "member_id",
                "item_id",
                "borrow_date",
                "due_date",
                "return_date",
            ],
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
        """Verify missing file is explained."""
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "Required data file is missing: items.csv"):
                load_data(
                    LibraryService(),
                    MemberService(),
                    LoanService(LibraryService(), MemberService()),
                )

    def test_missing_headers_are_explained(self):
        """Verify missing headers are explained."""

        self.write_csv("items.csv", ["item_id"], [{"item_id": "BK001"}])
        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "missing required column"):
                load_data(LibraryService(), MemberService(), LoanService(LibraryService(), MemberService()))

    def test_malformed_row_identifies_its_file_and_row(self):
        """Verify malformed row identifies its file and row."""
        self.write_csv(
            "items.csv",
            ["item_id", "name", "item_type", "author", "is_available"],
            [{"item_id": "BK001", "name": "One", "item_type": "Book", "author": "", "is_available": "yes"}],
        )

        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "items.csv row 2"):
                load_items()

    def test_short_row_identifies_its_file_and_row(self):
        """Verify short row identifies its file and row."""
        (self.directory / "items.csv").write_text(
            "item_id,name,item_type,author,is_available\nBK001,One\n",
            encoding="utf-8",
        )

        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "items.csv row 2: item_type"):
                load_items()

    def test_invalid_utf8_identifies_the_file(self):
        """Verify invalid utf8 identifies the file."""
        (self.directory / "items.csv").write_bytes(b"item_id,name\n\xff")

        with patch(f"{__name__}.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "Could not read items.csv"):
                load_items()

    def test_missing_loan_reference_identifies_its_row(self):
        """Verify missing loan reference identifies its row."""
        self.repository.save_members([member("Tor001")])
        self.repository.save_items([LibraryItem("BK001", "One", "Book")])
        self.write_csv(
            "loans.csv",
            ["loan_id", "member_id", "item_id", "borrow_date", "due_date", "return_date"],
            [
                {
                    "loan_id": "LN001",
                    "member_id": "Tor999",
                    "item_id": "BK001",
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
            with self.assertRaisesRegex(DataLoadError, "loans.csv row 2: member Tor999"):
                load_data(library, members, loans)


# Source: tests/test_reports.py

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

@unittest.skipIf(ReportService is None, "Install requirements.txt to run report tests")
class ReportServiceTests(unittest.TestCase):
    """Represent report service tests."""
    def test_missing_analytics_packages_show_a_clear_error(self):
        """Verify missing analytics packages show a clear error."""
        with patch.object(sys.modules[__name__], "pd", None), patch(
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


if __name__ == "__main__":
    if "--test" in sys.argv:
        unittest.main(argv=[sys.argv[0]])
    else:
        Main()
