from datetime import datetime


class Loan:
    def __init__(
        self,
        loan_id: str,
        member_id: str,
        item_id: str,
        borrow_date: datetime,
        due_date: datetime,
        return_date: datetime | None = None,
    ):
        self.__loan_id = self.validate_id("Loan ID", loan_id)
        self.__member_id = self.validate_id("Member ID", member_id)
        self.__item_id = self.validate_id("Item ID", item_id)
        self.borrow_date = self.validate_date("Borrow date", borrow_date)
        self.due_date = self.validate_date("Due date", due_date)
        self.return_date = self.validate_optional_date(return_date)

        # A loan cannot be due before it starts; this catches corrupt CSV data
        # as well as invalid values entered through the application.
        if self.due_date < self.borrow_date:
            raise ValueError("Due date cannot be before the borrow date")

        # Active loans have no return date. Once present, it must belong to
        # this loan rather than occurring before it was borrowed.
        if self.return_date is not None and self.return_date < self.borrow_date:
            raise ValueError("Return date cannot be before the borrow date")

    @property
    def loan_id(self) -> str:
        # Keep relationship IDs read-only so historical CSV loan records stay
        # internally consistent after a Loan has been created.
        return self.__loan_id

    @property
    def member_id(self) -> str:
        return self.__member_id

    @property
    def item_id(self) -> str:
        return self.__item_id

    @staticmethod
    def validate_id(label: str, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} cannot be empty")

        return value.strip()

    @staticmethod
    def validate_date(label: str, value: datetime) -> datetime:
        if not isinstance(value, datetime):
            raise ValueError(f"{label} must be a timestamp")

        return value

    @classmethod
    def validate_optional_date(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None

        return cls.validate_date("Return date", value)

    def is_overdue(self, now: datetime | None = None) -> bool:
        return self.return_date is None and self.due_date < (now or datetime.now())

    def describe(self) -> dict[str, str]:
        returned = "Not returned"

        if self.return_date is not None:
            returned = self.return_date.strftime("%d/%m/%Y %H:%M")

        return {
            "Loan ID": self.loan_id,
            "Member ID": self.member_id,
            "Item ID": self.item_id,
            "Borrowed": f"{self.borrow_date:%d/%m/%Y %H:%M}",
            "Due": f"{self.due_date:%d/%m/%Y %H:%M}",
            "Returned": returned,
        }
