"""CampusController: the Facade. The UI talks only to this class and only receives plain dicts."""
from enum import Enum

from . import config
from .domain.enums import ItemStatus, ItemType
from .domain.errors import ValidationError
from .domain.search import SearchCriteria
from .repositories.sqlite_repositories import (SqliteItemRepository, SqliteNotificationRepository,
                                               SqliteRequestRepository, SqliteUserRepository)
from .services.admin_service import AdminService
from .services.auth_service import AuthService
from .services.item_service import ItemService
from .services.matching_service import MatchingService
from .services.notification_service import NotificationService
from .services.report_manager import ReportManager
from .services.request_service import RequestService
from .services.search_service import SearchService


def _parse_enum(enum_class, value):
    if value in (None, ""):
        return None
    if isinstance(value, enum_class):
        return value
    text = str(value).strip()
    for member in enum_class:
        if text.lower() in (member.value.lower(), member.name.lower()):
            return member
    raise ValidationError("Invalid filter value.")


class CampusController:
    """Owns the services (composition). One controller = one login session."""

    def __init__(self, db):
        users = SqliteUserRepository(db)
        items = SqliteItemRepository(db)
        requests = SqliteRequestRepository(db)
        notifications = SqliteNotificationRepository(db)
        self._auth = AuthService(users)
        self._notifications = NotificationService(notifications)
        self._requests = RequestService(db, requests, items)
        self._requests.subscribe(self._notifications)            # Observer
        self._items = ItemService(db, items, self._requests)
        self._search = SearchService(items)
        self._matching = MatchingService(items, self._notifications)
        self._admin = AdminService(db, users, items, self._requests)
        self._reports = ReportManager(items)

    # ---- views (plain dicts so the UI never touches domain objects) ----------
    def _request_view(self, request):
        data = request.as_dict()
        data["item_title"] = self._items.get_item(request.item_id).title
        return data

    # ---- account -------------------------------------------------------------
    def register(self, name, email, password):
        return self._auth.register(name, email, password).as_dict()

    def create_admin(self, name, email, password):
        return self._auth.create_admin(name, email, password).as_dict()

    def login(self, email, password):
        return self._auth.login(email, password).as_dict()

    def logout(self):
        self._auth.logout()

    def current_user(self):
        user = self._auth.current_user()
        return user.as_dict() if user else None

    # ---- items ---------------------------------------------------------------
    def report_lost_item(self, title, category, description, keywords, location, event_date):
        owner = self._auth.require_student()
        item = self._items.create_lost_item(owner, title, category, description, keywords,
                                            location, event_date)
        matches = [dict(found.as_dict(), score=score) for found, score in self._matching.find_matches(item)]
        return {"item": item.as_dict(), "matches": matches}

    def post_found_item(self, title, category, description, keywords, location, event_date):
        owner = self._auth.require_student()
        item = self._items.create_found_item(owner, title, category, description, keywords,
                                             location, event_date)
        notified = 0
        if config.ENABLE_REVERSE_MATCHING:
            notified = self._matching.notify_possible_owners(item)
        return {"item": item.as_dict(), "owners_notified": notified}

    def create_listing(self, title, category, condition, price, description="", keywords="",
                       location="", event_date=None):
        owner = self._auth.require_student()
        return self._items.create_listing(owner, title, category, condition, price, description,
                                          keywords, location, event_date).as_dict()

    def search(self, keyword="", category=None, location="", item_type=None, status=None):
        self._auth.require_login()
        criteria = SearchCriteria(keyword=keyword, category=category or None, location=location,
                                  item_type=_parse_enum(ItemType, item_type),
                                  status=_parse_enum(ItemStatus, status))
        return [item.as_dict() for item in self._search.search(criteria)]

    def my_posts(self):
        return [i.as_dict() for i in self._items.my_posts(self._auth.require_student())]

    def edit_item(self, item_id, **fields):
        return self._items.edit_item(self._auth.require_student(), item_id, **fields).as_dict()

    def close_item(self, item_id):
        return self._items.close_item(self._auth.require_student(), item_id).as_dict()

    def remove_item(self, item_id):
        return self._items.remove_item(self._auth.require_student(), item_id).as_dict()

    # ---- requests ------------------------------------------------------------
    def submit_claim(self, item_id, proof):
        return self._request_view(self._requests.submit_claim(self._auth.require_student(), item_id, proof))

    def submit_purchase(self, item_id):
        return self._request_view(self._requests.submit_purchase(self._auth.require_student(), item_id))

    def my_requests(self):
        return [self._request_view(r) for r in self._requests.my_requests(self._auth.require_student())]

    def requests_for_my_items(self):
        user = self._auth.require_student()
        return [self._request_view(r) for r in self._requests.requests_for_my_items(user)]

    def accept_request(self, request_id, meetup_place, meetup_time):
        user = self._auth.require_student()
        return self._request_view(self._requests.accept(user, request_id, meetup_place, meetup_time))

    def reject_request(self, request_id):
        return self._request_view(self._requests.reject(self._auth.require_student(), request_id))

    def complete_request(self, request_id):
        return self._request_view(self._requests.complete(self._auth.require_student(), request_id))

    def cancel_request(self, request_id):
        return self._request_view(self._requests.cancel(self._auth.require_login(), request_id))

    # ---- notifications -------------------------------------------------------
    def notifications(self):
        user = self._auth.require_login()
        return [n.as_dict() for n in self._notifications.list_notifications(user.user_id)]

    def unread_count(self):
        return self._notifications.unread_count(self._auth.require_login().user_id)

    def mark_notification_read(self, notification_id):
        user = self._auth.require_login()
        return self._notifications.mark_read(user.user_id, notification_id).as_dict()

    # ---- admin ---------------------------------------------------------------
    def admin_accounts(self):
        self._auth.require_admin()
        return [u.as_dict() for u in self._admin.list_accounts()]

    def admin_deactivate(self, user_id):
        self._auth.require_admin()
        return self._admin.deactivate_user(user_id).as_dict()

    def admin_posts(self):
        self._auth.require_admin()
        return [i.as_dict() for i in self._admin.list_posts()]

    def admin_remove_item(self, item_id):
        admin = self._auth.require_admin()
        return self._admin.remove_item(admin.user_id, item_id).as_dict()

    def report(self, kind):
        self._auth.require_admin()
        reports = {"lost": self._reports.lost_report, "found": self._reports.found_report,
                   "listing": self._reports.listing_report}
        if kind not in reports:
            raise ValidationError("Unknown report.")
        return reports[kind]()
