"""Request hierarchy: ExchangeRequest (abstract), ClaimRequest, PurchaseRequest."""
from abc import ABC, abstractmethod
from datetime import datetime

from .enums import RequestStatus, RequestType
from .errors import ValidationError


class ExchangeRequest(ABC):
    # Table-driven State: the only legal status changes.
    _TRANSITIONS = {
        RequestStatus.PENDING: {RequestStatus.ACCEPTED, RequestStatus.REJECTED, RequestStatus.CANCELLED},
        RequestStatus.ACCEPTED: {RequestStatus.COMPLETED, RequestStatus.CANCELLED},
    }

    def __init__(self, request_id, requester_id, item_id, status=RequestStatus.PENDING,
                 meetup_place="", meetup_time="", created_at=None, updated_at=None):
        self._request_id = request_id
        self._requester_id = requester_id
        self._item_id = item_id
        self._status = status
        self._meetup_place = meetup_place or ""
        self._meetup_time = meetup_time or ""
        self._created_at = created_at or datetime.now()
        self._updated_at = updated_at or self._created_at

    def assign_id(self, request_id):
        """Set the id once, when the request is first saved."""
        if self._request_id is not None:
            raise RuntimeError("Request already has an id.")
        self._request_id = request_id

    @property
    def request_id(self):
        return self._request_id

    @property
    def requester_id(self):
        return self._requester_id

    @property
    def item_id(self):
        return self._item_id

    @property
    def status(self):
        return self._status

    @property
    def meetup_place(self):
        return self._meetup_place

    @property
    def meetup_time(self):
        return self._meetup_time

    @property
    def created_at(self):
        return self._created_at

    @property
    def updated_at(self):
        return self._updated_at

    def can_transition_to(self, status):
        return status in self._TRANSITIONS.get(self._status, set())

    def _move(self, status):
        if not self.can_transition_to(status):
            raise ValidationError(
                f"This request cannot change from {self._status.value} to {status.value}.")
        self._status = status
        self._updated_at = datetime.now()

    def accept(self, meetup_place, meetup_time):
        if not self.can_transition_to(RequestStatus.ACCEPTED):
            self._move(RequestStatus.ACCEPTED)  # raises the standard message
        place = (meetup_place or "").strip()
        time = (meetup_time or "").strip()
        if not place or not time:
            raise ValidationError("Meetup place and time are required.")
        self._move(RequestStatus.ACCEPTED)
        self._meetup_place, self._meetup_time = place, time

    def reject(self):
        self._move(RequestStatus.REJECTED)

    def cancel(self):
        self._move(RequestStatus.CANCELLED)

    def complete(self):
        self._move(RequestStatus.COMPLETED)

    @abstractmethod
    def validate(self):
        """Raise ValidationError when the request is not valid (differs per request type)."""

    @abstractmethod
    def request_type(self):
        """Return the RequestType."""

    def _extra_fields(self):
        return {}

    def as_dict(self):
        data = {
            "request_id": self._request_id,
            "request_type": self.request_type().value,
            "requester_id": self._requester_id,
            "item_id": self._item_id,
            "status": self._status.value,
            "meetup_place": self._meetup_place,
            "meetup_time": self._meetup_time,
            "created_at": self._created_at.isoformat(),
            "updated_at": self._updated_at.isoformat(),
        }
        data.update(self._extra_fields())
        return data


class ClaimRequest(ExchangeRequest):
    def __init__(self, *args, proof_description="", **kwargs):
        super().__init__(*args, **kwargs)
        self._proof_description = (proof_description or "").strip()

    @property
    def proof_description(self):
        return self._proof_description

    def request_type(self):
        return RequestType.CLAIM

    def validate(self):
        if not self._proof_description:
            raise ValidationError("Proof of ownership is required.")

    def _extra_fields(self):
        return {"proof_description": self._proof_description}


class PurchaseRequest(ExchangeRequest):
    def request_type(self):
        return RequestType.PURCHASE

    def validate(self):
        if not self._requester_id or not self._item_id:
            raise ValidationError("Requester and item are required.")
