"""Enumerations used across the system."""
from enum import Enum

from .errors import ValidationError


class Role(Enum):
    STUDENT = "STUDENT"
    ADMIN = "ADMIN"


class UserStatus(Enum):
    ACTIVE = "Active"
    DEACTIVATED = "Deactivated"


class ItemType(Enum):
    LOST = "LOST"
    FOUND = "FOUND"
    SECONDHAND = "SECONDHAND"


class ItemStatus(Enum):
    OPEN = "Open"
    CLOSED = "Closed"
    AVAILABLE = "Available"
    RESERVED = "Reserved"
    CLAIMED = "Claimed"
    SOLD = "Sold"
    REMOVED = "Removed"


class RequestType(Enum):
    CLAIM = "CLAIM"
    PURCHASE = "PURCHASE"


class RequestStatus(Enum):
    PENDING = "Pending"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class Category(Enum):
    """Fixed category list (design decision D-08) so category matching is reliable."""
    ELECTRONICS = "Electronics"
    TEXTBOOKS = "Textbooks"
    CLOTHING = "Clothing"
    ID_AND_CARDS = "ID and cards"
    KEYS = "Keys"
    BAGS_AND_BOTTLES = "Bags and bottles"
    FURNITURE = "Furniture"
    OTHER = "Other"

    @classmethod
    def parse(cls, value):
        if isinstance(value, cls):
            return value
        text = ("" if value is None else str(value)).strip().lower()
        for category in cls:
            if text in (category.value.lower(), category.name.lower()):
                return category
        raise ValidationError("Choose a category from the list.")
