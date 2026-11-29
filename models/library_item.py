from constants.theme import BLUE, GREEN, RED, RESET
from utils.identifiers import normalize_identifier


class LibraryItem:
    """Represent library item."""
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
