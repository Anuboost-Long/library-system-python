from datetime import date

from constants.theme import GREEN, RESET
from models.library_member import LibraryMember, NormalMember, PremiumMember
from services.member.member_service import MemberService
from services.csv_repository import CsvRepository
from ui.prompts import ask, show_error, show_header, show_success
from utils.check_date_valid import check_date_validity
from utils.identifiers import normalize_identifier


def validate_member_input(index: int, value: str) -> str | None:
    """Validate member input."""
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
    """Handle collect member."""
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
    """Display register menu."""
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
