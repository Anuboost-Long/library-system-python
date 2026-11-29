from constants.theme import GREEN, RESET
from services.library.library_service import LibraryService
from services.loan.loan_service import LoanService
from ui.prompts import show_error, show_header, show_lines, show_table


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
