from constants.theme import GREEN, RESET
from models.library_member import LibraryMember
from services.library.library_service import LibraryService
from services.loan.loan_service import LoanService
from services.member.member_service import MemberService
from services.csv_repository import CsvRepository
from ui.prompts import show_error, show_header, show_lines, show_success, show_table


RECORDS_PER_PAGE = 10


def show_borrow_menu(
    loan_service: LoanService,
    member_service: MemberService,
    library_service: LibraryService,
    repository: CsvRepository,
) -> None:
    """Display borrow menu."""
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
    """Handle select member."""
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
    """Handle select items."""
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
