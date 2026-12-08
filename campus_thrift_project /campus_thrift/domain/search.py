"""Search and matching abstractions: Searchable, SearchCriteria, MatchingStrategy."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from .enums import Category, ItemStatus, ItemType


@dataclass(frozen=True)
class SearchCriteria:
    """Value object. Text is stored lower-case and trimmed; every entered criterion must match."""
    keyword: str = ""
    category: Optional[Category] = None
    location: str = ""
    item_type: Optional[ItemType] = None
    status: Optional[ItemStatus] = None

    def __post_init__(self):
        object.__setattr__(self, "keyword", (self.keyword or "").strip().lower())
        object.__setattr__(self, "location", (self.location or "").strip().lower())
        category = self.category
        if category in ("", None):
            object.__setattr__(self, "category", None)
        elif not isinstance(category, Category):
            object.__setattr__(self, "category", Category.parse(category))


class Searchable(ABC):
    """Small interface (Interface Segregation): anything that can be filtered by SearchCriteria."""

    @abstractmethod
    def matches(self, criteria):
        """Return True when the object satisfies every entered criterion."""


class MatchingStrategy(ABC):
    """Strategy interface: swap the scoring rule without changing MatchingService."""

    @abstractmethod
    def score(self, lost, found):
        """Return how well a found item matches a lost report (higher is better)."""


class KeywordLocationMatching(MatchingStrategy):
    """1 point for the same category, 2 per shared keyword, 3 for the same location (case-insensitive)."""

    def __init__(self, category_weight=1, keyword_weight=2, location_weight=3):
        self._category_weight = category_weight
        self._keyword_weight = keyword_weight
        self._location_weight = location_weight

    @property
    def category_weight(self):
        return self._category_weight

    def score(self, lost, found):
        points = 0
        if lost.category is found.category:
            points += self._category_weight
        points += self._keyword_weight * len(set(lost.keywords) & set(found.keywords))
        if lost.location.strip().lower() == found.location.strip().lower():
            points += self._location_weight
        return points
