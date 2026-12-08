"""SQLite implementations of the repository interfaces."""
from datetime import date, datetime

from ..domain.enums import ItemStatus, ItemType, RequestStatus, RequestType, UserStatus
from ..domain.items import ItemFactory
from ..domain.notification import Notification
from ..domain.requests import ClaimRequest, PurchaseRequest
from ..domain.user import Admin, Student
from .interfaces import (ItemRepository, NotificationRepository, RequestRepository,
                         UserRepository)


class _IdGenerator:
    """PREFIX-0001 style ids. The highest number is read once per prefix, then counted in memory."""

    def __init__(self, db, table, column):
        self._db, self._table, self._column = db, table, column
        self._counters = {}

    def next(self, prefix):
        if prefix not in self._counters:
            row = self._db.query_one(
                f"SELECT MAX(CAST(SUBSTR({self._column}, ?) AS INTEGER)) AS top "
                f"FROM {self._table} WHERE {self._column} LIKE ?",
                (len(prefix) + 2, prefix + "-%"))
            self._counters[prefix] = row["top"] or 0
        self._counters[prefix] += 1
        return f"{prefix}-{self._counters[prefix]:04d}"


def _marks(values):
    return ",".join("?" for _ in values)


# --------------------------------------------------------------------------- users
class SqliteUserRepository(UserRepository):
    def __init__(self, db):
        self._db = db
        self._ids = _IdGenerator(db, "users", "user_id")

    def next_id(self, prefix):
        return self._ids.next(prefix)

    @staticmethod
    def _to_user(row):
        user_class = Admin if row["role"] == "ADMIN" else Student
        return user_class(row["user_id"], row["name"], row["email"], row["password_hash"],
                          row["salt"], UserStatus(row["status"]))

    def add(self, user):
        self._db.execute(
            "INSERT INTO users (user_id, role, name, email, password_hash, salt, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user.user_id, user.role().value, user.name, user.email, user.password_hash,
             user.salt, user.status.value))

    def update(self, user):
        self._db.execute("UPDATE users SET name = ?, status = ? WHERE user_id = ?",
                         (user.name, user.status.value, user.user_id))

    def find_by_id(self, user_id):
        row = self._db.query_one("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return self._to_user(row) if row else None

    def find_by_email(self, email):
        row = self._db.query_one("SELECT * FROM users WHERE email = ?", (email,))
        return self._to_user(row) if row else None

    def list_all(self):
        return [self._to_user(r) for r in self._db.query("SELECT * FROM users ORDER BY user_id")]


# --------------------------------------------------------------------------- items
class SqliteItemRepository(ItemRepository):
    def __init__(self, db):
        self._db = db
        self._ids = _IdGenerator(db, "items", "item_id")

    def next_id(self, prefix):
        return self._ids.next(prefix)

    @staticmethod
    def _to_item(row):
        return ItemFactory.create(
            ItemType(row["item_type"]), row["item_id"], row["owner_id"], row["title"],
            row["category"], row["description"], row["keywords"], row["location"],
            date.fromisoformat(row["event_date"]), status=ItemStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            condition=row["condition"], price=row["price"])

    @staticmethod
    def _values(item):
        condition = getattr(item, "condition", None)
        price = getattr(item, "price", None)
        return (item.title, item.category.value, item.description, ", ".join(item.keywords),
                item.location, item.event_date.isoformat(), item.status.value, condition, price)

    def add(self, item):
        self._db.execute(
            'INSERT INTO items (item_id, item_type, owner_id, title, category, description, '
            'keywords, location, event_date, status, "condition", price, created_at) '
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (item.item_id, item.item_type().value, item.owner_id) + self._values(item)
            + (item.created_at.isoformat(),))

    def update(self, item):
        self._db.execute(
            "UPDATE items SET title = ?, category = ?, description = ?, keywords = ?, "
            'location = ?, event_date = ?, status = ?, "condition" = ?, price = ? WHERE item_id = ?',
            self._values(item) + (item.item_id,))

    def _many(self, sql, params=()):
        return [self._to_item(r) for r in self._db.query(sql, params)]

    def find_by_id(self, item_id):
        row = self._db.query_one("SELECT * FROM items WHERE item_id = ?", (item_id,))
        return self._to_item(row) if row else None

    def find_by_owner(self, owner_id):
        return self._many("SELECT * FROM items WHERE owner_id = ? AND status != 'Removed' "
                          "ORDER BY created_at DESC", (owner_id,))

    def find_searchable(self):
        return self._many("SELECT * FROM items WHERE status != 'Removed'")

    def find_available_found(self, category):
        return self._many("SELECT * FROM items WHERE item_type = 'FOUND' AND status = 'Available' "
                          "AND category = ?", (category.value,))

    def find_open_lost(self, category):
        return self._many("SELECT * FROM items WHERE item_type = 'LOST' AND status = 'Open' "
                          "AND category = ?", (category.value,))


# --------------------------------------------------------------------------- requests
class SqliteRequestRepository(RequestRepository):
    def __init__(self, db):
        self._db = db
        self._ids = _IdGenerator(db, "requests", "request_id")

    def next_id(self, prefix):
        return self._ids.next(prefix)

    @staticmethod
    def _to_request(row):
        common = dict(status=RequestStatus(row["status"]), meetup_place=row["meetup_place"],
                      meetup_time=row["meetup_time"],
                      created_at=datetime.fromisoformat(row["created_at"]),
                      updated_at=datetime.fromisoformat(row["updated_at"]))
        args = (row["request_id"], row["requester_id"], row["item_id"])
        if row["request_type"] == RequestType.CLAIM.value:
            return ClaimRequest(*args, proof_description=row["proof_description"], **common)
        return PurchaseRequest(*args, **common)

    def add(self, request):
        self._db.execute(
            "INSERT INTO requests (request_id, request_type, requester_id, item_id, status, "
            "proof_description, meetup_place, meetup_time, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (request.request_id, request.request_type().value, request.requester_id,
             request.item_id, request.status.value, getattr(request, "proof_description", None),
             request.meetup_place, request.meetup_time, request.created_at.isoformat(),
             request.updated_at.isoformat()))

    def update(self, request):
        self._db.execute(
            "UPDATE requests SET status = ?, meetup_place = ?, meetup_time = ?, updated_at = ? "
            "WHERE request_id = ?",
            (request.status.value, request.meetup_place, request.meetup_time,
             request.updated_at.isoformat(), request.request_id))

    def _many(self, sql, params=()):
        return [self._to_request(r) for r in self._db.query(sql, params)]

    def find_by_id(self, request_id):
        row = self._db.query_one("SELECT * FROM requests WHERE request_id = ?", (request_id,))
        return self._to_request(row) if row else None

    def find_by_requester(self, requester_id):
        return self._many("SELECT * FROM requests WHERE requester_id = ? ORDER BY created_at DESC",
                          (requester_id,))

    def find_by_item(self, item_id, statuses=None):
        if statuses:
            return self._many(
                f"SELECT * FROM requests WHERE item_id = ? AND status IN ({_marks(statuses)}) "
                "ORDER BY created_at", (item_id, *[s.value for s in statuses]))
        return self._many("SELECT * FROM requests WHERE item_id = ? ORDER BY created_at", (item_id,))

    def find_for_owner(self, owner_id):
        return self._many(
            "SELECT r.* FROM requests r JOIN items i ON i.item_id = r.item_id "
            "WHERE i.owner_id = ? ORDER BY r.created_at DESC", (owner_id,))


# --------------------------------------------------------------------------- notifications
class SqliteNotificationRepository(NotificationRepository):
    def __init__(self, db):
        self._db = db
        self._ids = _IdGenerator(db, "notifications", "notification_id")

    def next_id(self, prefix):
        return self._ids.next(prefix)

    @staticmethod
    def _to_notification(row):
        return Notification(row["notification_id"], row["recipient_id"], row["message"],
                            row["related_request_id"], bool(row["is_read"]),
                            datetime.fromisoformat(row["created_at"]))

    def add(self, n):
        self._db.execute(
            "INSERT INTO notifications (notification_id, recipient_id, message, related_request_id, "
            "is_read, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (n.notification_id, n.recipient_id, n.message, n.related_request_id,
             int(n.is_read), n.created_at.isoformat()))

    def update(self, n):
        self._db.execute("UPDATE notifications SET is_read = ? WHERE notification_id = ?",
                         (int(n.is_read), n.notification_id))

    def find_by_id(self, notification_id):
        row = self._db.query_one("SELECT * FROM notifications WHERE notification_id = ?",
                                 (notification_id,))
        return self._to_notification(row) if row else None

    def find_by_recipient(self, recipient_id):
        rows = self._db.query("SELECT * FROM notifications WHERE recipient_id = ? "
                              "ORDER BY created_at DESC", (recipient_id,))
        return [self._to_notification(r) for r in rows]

    def count_unread(self, recipient_id):
        row = self._db.query_one("SELECT COUNT(*) AS n FROM notifications "
                                 "WHERE recipient_id = ? AND is_read = 0", (recipient_id,))
        return row["n"]
