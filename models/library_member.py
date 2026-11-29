"""Library member model built on the shared person details."""

from datetime import date, datetime

from models.person import Person
from utils.check_date_valid import check_date_validity
from utils.identifiers import normalize_identifier


class LibraryMember(Person):
    """Represent a registered library member and their membership details."""

    def __init__(
        self,
        name: str,
        dob: str,
        email: str,
        phone: str,
        member_id: str,
        registered_at: str,
    ):
        """Create a member with a unique member ID and registration date."""
        super().__init__(name=name, dob=dob, phone=phone, email=email)
        self.__member_id = self.validate_member_id(member_id)
        self.registered_at = registered_at

    @property
    def member_id(self):
        # A member ID is read-only because loans store it as their relationship
        # key; changing it would leave existing loans pointing nowhere.
        """Handle member id."""
        return self.__member_id

    @staticmethod
    def validate_member_id(value: str) -> str:
        """Validate member id."""
        return normalize_identifier("Member ID", "Tor", value)

    @property
    def registered_at(self):
        """Handle registered at."""
        return self.__registered_at

    @registered_at.setter
    def registered_at(self, value):
        # Assigning through this setter in __init__ means the same validation
        # also applies if registration data is changed later.
        """Handle registered at."""
        if not check_date_validity(value=value, max_date=date.today()):
            raise ValueError("Invalid date")
        self.__registered_at = datetime.strptime(value, "%d/%m/%Y").date()

    def describe(self) -> dict[str, str]:
        """Handle describe."""
        return {
            "Member ID": self.member_id,
            "Name": self.name,
            "Type": self.membership_name,
            "Email": self.email,
            "Phone": self.phone,
            "Registered": f"{self.registered_at:%d/%m/%Y}",
        }

    @property
    def membership_name(self) -> str:
        """Handle membership name."""
        raise NotImplementedError

    def loan_period(self) -> int:
        """Handle loan period."""
        raise NotImplementedError

    def borrowing_limit(self) -> int:
        """Handle borrowing limit."""
        raise NotImplementedError


class NormalMember(LibraryMember):
    """Represent normal member."""
    @property
    def membership_name(self) -> str:
        """Handle membership name."""
        return "Normal"

    def loan_period(self) -> int:
        """Handle loan period."""
        return 7

    def borrowing_limit(self) -> int:
        """Handle borrowing limit."""
        return 5


class PremiumMember(LibraryMember):
    """Represent premium member."""
    @property
    def membership_name(self) -> str:
        """Handle membership name."""
        return "Premium"

    def loan_period(self) -> int:
        """Handle loan period."""
        return 14

    def borrowing_limit(self) -> int:
        """Handle borrowing limit."""
        return 7
