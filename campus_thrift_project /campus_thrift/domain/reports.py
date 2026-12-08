"""Report hierarchy: Report (abstract) with one subclass per report."""
from abc import ABC, abstractmethod

from .enums import ItemStatus, ItemType


class Report(ABC):
    def __init__(self, title):
        self._title = title

    @property
    def title(self):
        return self._title

    @abstractmethod
    def generate(self, items):
        """Return the report as text (differs for each report)."""

    def _render(self, rows):
        lines = [self._title, "=" * len(self._title), f"Total: {len(rows)}"]
        lines.extend(rows)
        return "\n".join(lines)


class ActiveLostReport(Report):
    def __init__(self):
        super().__init__("Active lost items")

    def generate(self, items):
        rows = [item.get_details() + f"  ({item.item_id})" for item in items
                if item.item_type() is ItemType.LOST and item.status is ItemStatus.OPEN]
        return self._render(rows)


class ActiveFoundReport(Report):
    def __init__(self):
        super().__init__("Active found items")

    def generate(self, items):
        active = (ItemStatus.AVAILABLE, ItemStatus.RESERVED)
        rows = [item.get_details() + f"  ({item.item_id})" for item in items
                if item.item_type() is ItemType.FOUND and item.status in active]
        return self._render(rows)


class ActiveListingReport(Report):
    def __init__(self):
        super().__init__("Active for-sale items")

    def generate(self, items):
        active = (ItemStatus.AVAILABLE, ItemStatus.RESERVED)
        rows = [item.get_details() + f"  ({item.item_id})" for item in items
                if item.item_type() is ItemType.SECONDHAND and item.status in active]
        return self._render(rows)
