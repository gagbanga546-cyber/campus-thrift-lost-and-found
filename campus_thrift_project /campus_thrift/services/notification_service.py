"""NotificationService: in-app notifications. Subscribes to request events (Observer pattern)."""
from ..domain.enums import RequestType
from ..domain.errors import ValidationError
from ..domain.notification import Notification


class NotificationService:
    def __init__(self, notification_repo):
        self._repo = notification_repo

    def notify(self, recipient_id, message, related_request_id=None):
        notification = Notification(self._repo.next_id("NTF"), recipient_id, message, related_request_id)
        self._repo.add(notification)
        return notification

    def on_request_event(self, event, request, item, actor_id):
        kind = "claim" if request.request_type() is RequestType.CLAIM else "purchase"
        title, rid = item.title, request.request_id
        if event == "submitted":
            self.notify(item.owner_id, f"New {kind} request for '{title}'.", rid)
        elif event == "accepted":
            self.notify(request.requester_id,
                        f"Your {kind} request for '{title}' was accepted. "
                        f"Meet at {request.meetup_place} on {request.meetup_time}.", rid)
        elif event == "rejected":
            self.notify(request.requester_id, f"Your {kind} request for '{title}' was not accepted.", rid)
        elif event == "cancelled":
            if actor_id == request.requester_id:
                self.notify(item.owner_id, f"The {kind} request for '{title}' was cancelled by the requester.", rid)
            else:
                self.notify(request.requester_id, f"Your {kind} request for '{title}' was cancelled by the poster.", rid)
        elif event == "completed":
            self.notify(request.requester_id, f"Your {kind} request for '{title}' is complete.", rid)
        elif event == "item_removed":
            self.notify(request.requester_id,
                        f"Your {kind} request for '{title}' was cancelled because the item was removed.", rid)

    def list_notifications(self, user_id):
        return self._repo.find_by_recipient(user_id)

    def unread_count(self, user_id):
        return self._repo.count_unread(user_id)

    def mark_read(self, user_id, notification_id):
        notification = self._repo.find_by_id(notification_id)
        if notification is None or notification.recipient_id != user_id:
            raise ValidationError("Notification not found.")
        notification.mark_read()
        self._repo.update(notification)
        return notification
