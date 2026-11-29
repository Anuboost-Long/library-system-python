from models.library_item import LibraryItem
from utils.identifiers import normalize_identifier


class LibraryService:
    """Represent library service."""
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
