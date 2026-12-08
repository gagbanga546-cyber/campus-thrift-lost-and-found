"""SearchService: keyword, category, and location search with item-type and status filters."""


class SearchService:
    def __init__(self, item_repo):
        self._items = item_repo

    def search(self, criteria):
        """Every item is a Searchable. Results: most matching fields first, then newest first."""
        results = [item for item in self._items.find_searchable() if item.matches(criteria)]
        results.sort(key=lambda item: (item.matching_fields(criteria), item.created_at), reverse=True)
        return results
