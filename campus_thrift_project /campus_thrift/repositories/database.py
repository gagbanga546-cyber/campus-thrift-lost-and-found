"""SQLite connection, schema, and transactions."""
import sqlite3
from contextlib import contextmanager

from ..domain.errors import ValidationError

SAVE_FAILED = "Could not save your changes. Please try again."

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    item_id TEXT PRIMARY KEY,
    item_type TEXT NOT NULL,
    owner_id TEXT NOT NULL REFERENCES users(user_id),
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    keywords TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL,
    event_date TEXT NOT NULL,
    status TEXT NOT NULL,
    "condition" TEXT,
    price REAL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_owner ON items(owner_id);
CREATE INDEX IF NOT EXISTS idx_items_type_status_cat ON items(item_type, status, category);
CREATE TABLE IF NOT EXISTS requests (
    request_id TEXT PRIMARY KEY,
    request_type TEXT NOT NULL,
    requester_id TEXT NOT NULL REFERENCES users(user_id),
    item_id TEXT NOT NULL REFERENCES items(item_id),
    status TEXT NOT NULL,
    proof_description TEXT,
    meetup_place TEXT,
    meetup_time TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_requests_item ON requests(item_id, status);
CREATE INDEX IF NOT EXISTS idx_requests_requester ON requests(requester_id);
CREATE TABLE IF NOT EXISTS notifications (
    notification_id TEXT PRIMARY KEY,
    recipient_id TEXT NOT NULL REFERENCES users(user_id),
    message TEXT NOT NULL,
    related_request_id TEXT,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient_id, is_read);
"""


class Database:
    """One shared connection. Multi-step changes run inside transaction() so they commit together."""

    def __init__(self, path=":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.isolation_level = None          # we control BEGIN/COMMIT ourselves
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._depth = 0

    def execute(self, sql, params=()):
        try:
            return self._conn.execute(sql, params)
        except sqlite3.Error as error:
            raise ValidationError(SAVE_FAILED) from error

    def query(self, sql, params=()):
        return self._conn.execute(sql, params).fetchall()

    def query_one(self, sql, params=()):
        return self._conn.execute(sql, params).fetchone()

    @contextmanager
    def transaction(self):
        """Nested use joins the outer transaction. Any error rolls everything back."""
        if self._depth == 0:
            self._conn.execute("BEGIN")
        self._depth += 1
        try:
            yield
        except BaseException:
            self._depth -= 1
            if self._depth == 0:
                self._conn.execute("ROLLBACK")
            raise
        else:
            self._depth -= 1
            if self._depth == 0:
                self._conn.execute("COMMIT")

    def close(self):
        self._conn.close()
