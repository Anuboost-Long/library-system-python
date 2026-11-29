from constants.theme import GREEN, RESET
from models.library_item import LibraryItem
from services.library.library_service import LibraryService
from services.csv_repository import CsvRepository
from ui.prompts import ask, show_error, show_header, show_success


def validate_item_input(index: int, value: str) -> str | None:
    """Validate item input."""
    labels = ("Item ID", "Name", "Item type")
    if index < len(labels) and not value:
        return f"{labels[index]} cannot be empty."
    return None


def collect_item() -> LibraryItem | None:
    """Handle collect item."""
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
    """Display add item menu."""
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
