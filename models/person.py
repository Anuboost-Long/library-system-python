"""Base model for people stored by the library system."""

from utils.check_date_valid import check_date_validity
from datetime import date, datetime


class Person:
    """Store and validate a person's contact details."""

    def __init__(self, name: str, dob: str, phone: str, email: str):
        """Create a person from validated identity and contact information."""
        self.name = name
        self.dob = dob
        self.phone = phone
        self.email = email

    @property
    def name(self):
        """Handle name."""
        return self.__name

    @name.setter
    def name(self, value: str):
        # The setter is used by __init__ and by later assignments, so a Person
        # cannot be created valid and then changed into an invalid state.
        """Handle name."""
        if not value.strip():
            raise ValueError("Name cannot be empty")
        self.__name = value.strip()

    @property
    def dob(self):
        """Handle dob."""
        return self.__dob

    @dob.setter
    def dob(self, value: str):
        # Use today's date as the upper bound because a valid format alone
        # would still allow a date of birth in the future.
        """Handle dob."""
        if not check_date_validity(value=value.strip(), max_date=date.today()):
            raise ValueError("Invalid date of birth")
        self.__dob = datetime.strptime(value, "%d/%m/%Y").date()

    @property
    def phone(self):
        """Handle phone."""
        return self.__phone

    @phone.setter
    def phone(self, value: str):
        """Handle phone."""
        if not value.strip():
            raise ValueError("Phone cannot be empty")
        self.__phone = value.strip()

    @property
    def email(self):
        """Handle email."""
        return self.__email

    @email.setter
    def email(self, value: str):
        """Handle email."""
        if "@" not in value.strip():
            raise ValueError("Invalid email")
        self.__email = value.strip()

    def describe(self) -> str:
        """Handle describe."""
        return (
            f"Name: {self.name}\n"
            f"Date of birth: {self.dob:%d/%m/%Y}\n"
            f"Email: {self.email}\n"
            f"Phone: {self.phone}"
        )
