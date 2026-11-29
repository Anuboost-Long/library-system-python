from constants.theme import GREEN, RESET
from models.library_member import LibraryMember
from models.loan import Loan
from services.loan.loan_service import LoanService
from services.member.member_service import MemberService
from services.library.library_service import LibraryService
from services.csv_repository import CsvRepository
from ui.borrow_menu import select_member
from ui.prompts import show_error, show_header, show_lines, show_success, show_table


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
