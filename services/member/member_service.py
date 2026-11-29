from models.library_member import LibraryMember
from utils.identifiers import normalize_identifier


class MemberService:
    """Represent member service."""
    def __init__(self):
        """Initialize this object."""
        self.__members: dict[str, LibraryMember] = {}

    def register(self, member: LibraryMember) -> None:
        """Handle register."""
        self.register_members([member])

    def register_members(self, members: list[LibraryMember]) -> None:
        """Handle register members."""
        member_ids = [member.member_id for member in members]

        # Validate the complete batch first so importing one duplicate cannot
        # leave only part of a CSV member list registered.
        if len(member_ids) != len(set(member_ids)) or any(
            member_id in self.__members for member_id in member_ids
        ):
            raise ValueError("Member already exists")

        self.__members.update({member.member_id: member for member in members})

    def get_member(self, member_id: str) -> LibraryMember | None:
        """Return member."""
        try:
            return self.__members.get(
                normalize_identifier("Member ID", "Tor", member_id)
            )
        # Keep expected failures in this operation recoverable.
        except ValueError:
            return None

    def get_all_members(self) -> list[LibraryMember]:
        """Return all members."""
        return list(self.__members.values())

    def get_members(self, offset: int, limit: int) -> list[LibraryMember]:
        """Return members."""
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("Offset must be a non-negative integer")

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer")

        return list(self.__members.values())[offset : offset + limit]
