"""In-app notification record."""
from datetime import datetime


class Notification:
    def __init__(self, notification_id, recipient_id, message, related_request_id=None,
                 is_read=False, created_at=None):
        self._notification_id = notification_id
        self._recipient_id = recipient_id
        self._message = message
        self._related_request_id = related_request_id
        self._is_read = is_read
        self._created_at = created_at or datetime.now()

    @property
    def notification_id(self):
        return self._notification_id

    @property
    def recipient_id(self):
        return self._recipient_id

    @property
    def message(self):
        return self._message

    @property
    def related_request_id(self):
        return self._related_request_id

    @property
    def is_read(self):
        return self._is_read

    @property
    def created_at(self):
        return self._created_at

    def mark_read(self):
        self._is_read = True

    def as_dict(self):
        return {
            "notification_id": self._notification_id,
            "recipient_id": self._recipient_id,
            "message": self._message,
            "related_request_id": self._related_request_id,
            "is_read": self._is_read,
            "created_at": self._created_at.isoformat(),
        }
