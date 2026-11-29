import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from models.library_item import LibraryItem
from models.library_member import NormalMember, PremiumMember
from models.loan import Loan
from services.csv_repository import CsvRepository
from services.data_loader import DataLoadError, load_data, load_items
from services.library.library_service import LibraryService
from services.loan.loan_service import LoanService
from services.member.member_service import MemberService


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
        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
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
        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
            load_data(library, members, loans)

        self.assertIsNotNone(members.get_member("Tor001"))
        self.assertIsNotNone(library.get_item("BK00001"))
        self.assertIsNotNone(loans.get_loan("LN-1"))

    def test_missing_file_is_explained(self):
        """Verify missing file is explained."""
        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "Required data file is missing: items.csv"):
                load_data(
                    LibraryService(),
                    MemberService(),
                    LoanService(LibraryService(), MemberService()),
                )

    def test_missing_headers_are_explained(self):
        """Verify missing headers are explained."""

        self.write_csv("items.csv", ["item_id"], [{"item_id": "BK001"}])
        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "missing required column"):
                load_data(LibraryService(), MemberService(), LoanService(LibraryService(), MemberService()))

    def test_malformed_row_identifies_its_file_and_row(self):
        """Verify malformed row identifies its file and row."""
        self.write_csv(
            "items.csv",
            ["item_id", "name", "item_type", "author", "is_available"],
            [{"item_id": "BK001", "name": "One", "item_type": "Book", "author": "", "is_available": "yes"}],
        )

        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "items.csv row 2"):
                load_items()

    def test_short_row_identifies_its_file_and_row(self):
        """Verify short row identifies its file and row."""
        (self.directory / "items.csv").write_text(
            "item_id,name,item_type,author,is_available\nBK001,One\n",
            encoding="utf-8",
        )

        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "items.csv row 2: item_type"):
                load_items()

    def test_invalid_utf8_identifies_the_file(self):
        """Verify invalid utf8 identifies the file."""
        (self.directory / "items.csv").write_bytes(b"item_id,name\n\xff")

        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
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
        with patch("services.data_loader.DATA_DIRECTORY", self.directory):
            with self.assertRaisesRegex(DataLoadError, "loans.csv row 2: member Tor999"):
                load_data(library, members, loans)

