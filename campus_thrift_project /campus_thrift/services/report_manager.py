"""ReportManager: produce the active-item reports."""
from ..domain.reports import ActiveFoundReport, ActiveListingReport, ActiveLostReport


class ReportManager:
    def __init__(self, item_repo):
        self._items = item_repo

    def lost_report(self):
        return ActiveLostReport().generate(self._items.find_searchable())

    def found_report(self):
        return ActiveFoundReport().generate(self._items.find_searchable())

    def listing_report(self):
        return ActiveListingReport().generate(self._items.find_searchable())
