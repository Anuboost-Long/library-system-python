import unittest
from datetime import datetime, timedelta

from models.library_item import LibraryItem
from models.library_member import NormalMember, PremiumMember
from models.loan import Loan
from services.library.library_service import LibraryService
from services.loan.loan_service import LoanService
from services.member.member_service import MemberService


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
