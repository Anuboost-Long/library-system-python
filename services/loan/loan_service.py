from datetime import datetime, timedelta

from models.library_item import LibraryItem
from models.library_member import LibraryMember
from models.loan import Loan
from services.library.library_service import LibraryService
from services.member.member_service import MemberService
from utils.identifiers import normalize_identifier


class LoanService:
    """Represent loan service."""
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
