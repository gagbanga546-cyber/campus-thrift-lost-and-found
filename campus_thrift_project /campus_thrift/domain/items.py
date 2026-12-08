"""Item hierarchy.

Searchable <- Item (abstract) <- LostItem
                              <- RequestableItem (abstract) <- FoundItem, SecondHandItem

LostItem extends Item directly because a lost report cannot receive requests
(putting it under RequestableItem would break Liskov Substitution).
"""
import math
from abc import ABC, abstractmethod
from datetime import date, datetime

from .enums import Category, ItemStatus, ItemType
from .errors import ValidationError
from .search import Searchable

CANNOT_CHANGE = "This item cannot be changed."
CANCEL_FIRST = "Cancel the accepted request first."


def _require(value, field):
    text = "" if value is None else str(value).strip()
    if not text:
        raise ValidationError(f"{field} is required.")
    return text


def parse_keywords(value):
    """Accept 'a, b, c' or a list; return unique lower-case keywords in order."""
    if value is None:
        return []
    parts = value.split(",") if isinstance(value, str) else list(value)
    keywords = []
    for part in parts:
        keyword = str(part).strip().lower()
        if keyword and keyword not in keywords:
            keywords.append(keyword)
    return keywords


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise ValidationError("Enter a valid date that is not in the future.")


def parse_price(value):
    try:
        price = float(value)
    except (TypeError, ValueError):
        raise ValidationError("Price must be a number that is 0 or more.")
    if math.isnan(price) or math.isinf(price) or price < 0:
        raise ValidationError("Price must be a number that is 0 or more.")
    return round(price, 2)


class Item(Searchable, ABC):
    _DEFAULT_STATUS = None
    _DATE_NOT_IN_FUTURE = False

    def __init__(self, item_id, owner_id, title, category, description, keywords,
                 location, event_date, status=None, created_at=None):
        self._item_id = item_id
        self._owner_id = owner_id
        self._title = _require(title, "Title")
        self._category = Category.parse(category)
        self._description = (description or "").strip()
        self._keywords = parse_keywords(keywords)
        self._location = _require(location, "Location")
        self._event_date = self._checked_date(event_date)
        self._status = status or self._DEFAULT_STATUS
        self._created_at = created_at or datetime.now()

    def assign_id(self, item_id):
        """Set the id once, when the item is first saved (so failed validation wastes no id)."""
        if self._item_id is not None:
            raise RuntimeError("Item already has an id.")
        self._item_id = item_id

    # ---- read-only access -------------------------------------------------
    @property
    def item_id(self):
        return self._item_id

    @property
    def owner_id(self):
        return self._owner_id

    @property
    def title(self):
        return self._title

    @property
    def category(self):
        return self._category

    @property
    def description(self):
        return self._description

    @property
    def keywords(self):
        return list(self._keywords)

    @property
    def location(self):
        return self._location

    @property
    def event_date(self):
        return self._event_date

    @property
    def status(self):
        return self._status

    @property
    def created_at(self):
        return self._created_at

    # ---- helpers ----------------------------------------------------------
    def _checked_date(self, value):
        parsed = parse_date(value)
        if self._DATE_NOT_IN_FUTURE and parsed > date.today():
            raise ValidationError("Enter a valid date that is not in the future.")
        return parsed

    def _text_fields(self):
        return [
            self._title.lower(),
            self._description.lower(),
            " ".join(self._keywords),
            self._category.value.lower(),
            self._location.lower(),
        ]

    # ---- Searchable -------------------------------------------------------
    def matches(self, criteria):
        """Every entered criterion must match. Removed items never match."""
        if self._status is ItemStatus.REMOVED:
            return False
        if criteria.item_type is not None and criteria.item_type is not self.item_type():
            return False
        if criteria.status is not None and criteria.status is not self._status:
            return False
        if criteria.category is not None and criteria.category is not self._category:
            return False
        if criteria.location and criteria.location not in self._location.lower():
            return False
        if criteria.keyword and not any(criteria.keyword in text for text in self._text_fields()):
            return False
        return True

    def matching_fields(self, criteria):
        """Number of fields that matched; used to rank search results."""
        count = 0
        if criteria.keyword:
            count += sum(1 for text in self._text_fields() if criteria.keyword in text)
        if criteria.category is not None and criteria.category is self._category:
            count += 1
        if criteria.location and criteria.location in self._location.lower():
            count += 1
        return count

    # ---- changes ----------------------------------------------------------
    def update_details(self, title=None, category=None, description=None,
                       keywords=None, location=None, event_date=None):
        """Validate every new value first, then apply them all (nothing is half-changed)."""
        self._assert_editable()
        new_title = _require(title, "Title") if title is not None else self._title
        new_category = Category.parse(category) if category is not None else self._category
        new_description = description.strip() if description is not None else self._description
        new_keywords = parse_keywords(keywords) if keywords is not None else self._keywords
        new_location = _require(location, "Location") if location is not None else self._location
        new_date = self._checked_date(event_date) if event_date is not None else self._event_date
        self._title, self._category, self._description = new_title, new_category, new_description
        self._keywords, self._location, self._event_date = new_keywords, new_location, new_date

    @abstractmethod
    def _assert_editable(self):
        """Raise ValidationError when the item cannot be edited in its current status."""

    @abstractmethod
    def remove(self, force=False):
        """Soft delete: set the status to Removed."""

    @abstractmethod
    def item_type(self):
        """Return the ItemType."""

    @abstractmethod
    def get_details(self):
        """Return a one-line description (differs for each item type)."""

    def _extra_fields(self):
        return {}

    def as_dict(self):
        data = {
            "item_id": self._item_id,
            "item_type": self.item_type().value,
            "owner_id": self._owner_id,
            "title": self._title,
            "category": self._category.value,
            "description": self._description,
            "keywords": ", ".join(self._keywords),
            "location": self._location,
            "date": self._event_date.isoformat(),
            "status": self._status.value,
            "created_at": self._created_at.isoformat(),
            "details": self.get_details(),
        }
        data.update(self._extra_fields())
        return data


class LostItem(Item):
    _DEFAULT_STATUS = ItemStatus.OPEN
    _DATE_NOT_IN_FUTURE = True

    def item_type(self):
        return ItemType.LOST

    def close(self):
        if self._status is not ItemStatus.OPEN:
            raise ValidationError(CANNOT_CHANGE)
        self._status = ItemStatus.CLOSED

    def remove(self, force=False):
        if self._status not in (ItemStatus.OPEN, ItemStatus.CLOSED):
            raise ValidationError(CANNOT_CHANGE)
        self._status = ItemStatus.REMOVED

    def _assert_editable(self):
        if self._status is not ItemStatus.OPEN:
            raise ValidationError(CANNOT_CHANGE)

    def get_details(self):
        return (f"LOST: {self._title} ({self._category.value}) - last seen at "
                f"{self._location} on {self._event_date} [{self._status.value}]")


class RequestableItem(Item, ABC):
    """An item that can receive claim or purchase requests."""
    _DEFAULT_STATUS = ItemStatus.AVAILABLE

    def is_requestable(self):
        return self._status is ItemStatus.AVAILABLE

    def reserve(self):
        """Available -> Reserved (BR-05: only one accepted request per item)."""
        if not self.is_requestable():
            raise ValidationError("This item is not available for requests.")
        self._status = ItemStatus.RESERVED

    def release(self):
        """Reserved -> Available (the accepted request was cancelled)."""
        if self._status is not ItemStatus.RESERVED:
            raise ValidationError(CANNOT_CHANGE)
        self._status = ItemStatus.AVAILABLE

    @abstractmethod
    def complete_exchange(self):
        """Reserved -> Claimed or Sold, depending on the item type."""

    def _finish(self, final_status):
        if self._status is not ItemStatus.RESERVED:
            raise ValidationError(CANNOT_CHANGE)
        self._status = final_status

    def remove(self, force=False):
        if self._status is ItemStatus.AVAILABLE:
            self._status = ItemStatus.REMOVED
        elif self._status is ItemStatus.RESERVED:
            if not force:
                raise ValidationError(CANCEL_FIRST)
            self._status = ItemStatus.REMOVED
        else:
            raise ValidationError(CANNOT_CHANGE)

    def _assert_editable(self):
        if self._status is ItemStatus.RESERVED:
            raise ValidationError(CANCEL_FIRST)
        if self._status is not ItemStatus.AVAILABLE:
            raise ValidationError(CANNOT_CHANGE)


class FoundItem(RequestableItem):
    _DATE_NOT_IN_FUTURE = True

    def item_type(self):
        return ItemType.FOUND

    def complete_exchange(self):
        self._finish(ItemStatus.CLAIMED)

    def get_details(self):
        return (f"FOUND: {self._title} ({self._category.value}) - found at "
                f"{self._location} on {self._event_date} [{self._status.value}]")


class SecondHandItem(RequestableItem):
    def __init__(self, item_id, owner_id, title, category, description, keywords,
                 location, event_date, status=None, created_at=None, condition=None, price=None):
        super().__init__(item_id, owner_id, title, category, description, keywords,
                         location, event_date, status, created_at)
        self._condition = _require(condition, "Condition")
        self._price = parse_price(price)

    @property
    def condition(self):
        return self._condition

    @property
    def price(self):
        return self._price

    def item_type(self):
        return ItemType.SECONDHAND

    def update_details(self, condition=None, price=None, **fields):
        self._assert_editable()
        new_condition = _require(condition, "Condition") if condition is not None else self._condition
        new_price = parse_price(price) if price is not None else self._price
        super().update_details(**fields)
        self._condition, self._price = new_condition, new_price

    def complete_exchange(self):
        self._finish(ItemStatus.SOLD)

    def get_details(self):
        return (f"FOR SALE: {self._title} ({self._category.value}), {self._condition}, "
                f"${self._price:.2f} - pickup at {self._location} [{self._status.value}]")

    def _extra_fields(self):
        return {"condition": self._condition, "price": self._price}


class ItemFactory:
    """Creates the correct Item subclass from the user's input (Factory pattern)."""

    _CLASSES = {
        ItemType.LOST: LostItem,
        ItemType.FOUND: FoundItem,
        ItemType.SECONDHAND: SecondHandItem,
    }

    @classmethod
    def create(cls, item_type, item_id, owner_id, title, category, description="",
               keywords="", location="", event_date=None, status=None, created_at=None,
               condition=None, price=None):
        item_class = cls._CLASSES[item_type]
        event_date = date.today() if event_date in (None, "") else event_date
        args = (item_id, owner_id, title, category, description, keywords, location, event_date)
        if item_type is ItemType.SECONDHAND:
            return item_class(*args, status=status, created_at=created_at,
                              condition=condition, price=price)
        return item_class(*args, status=status, created_at=created_at)
