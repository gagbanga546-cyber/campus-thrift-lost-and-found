"""MatchingService: suggest found items for a lost report using a MatchingStrategy."""
import heapq

from .. import config
from ..domain.search import KeywordLocationMatching


class MatchingService:
    def __init__(self, item_repo, notification_service, strategy=None):
        self._items = item_repo
        self._notifications = notification_service
        self._strategy = strategy or KeywordLocationMatching()

    def find_matches(self, lost):
        """Available found items in the same category, best score first (ties: newest first)."""
        candidates = self._items.find_available_found(lost.category)
        scored = [(self._strategy.score(lost, found), found.created_at, found) for found in candidates]
        top = heapq.nlargest(config.MAX_SUGGESTIONS, scored, key=lambda row: (row[0], row[1]))
        return [(found, score) for score, _, found in top]

    def notify_possible_owners(self, found):
        """Reverse matching: tell owners of open lost reports that a possible match was posted."""
        notified = 0
        for lost in self._items.find_open_lost(found.category):
            if self._strategy.score(lost, found) >= config.MIN_SCORE_TO_NOTIFY:
                self._notifications.notify(
                    lost.owner_id,
                    f"A found item that may match your lost '{lost.title}' was posted: "
                    f"'{found.title}' at {found.location}.")
                notified += 1
        return notified
