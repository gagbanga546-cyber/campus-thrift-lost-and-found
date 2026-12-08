"""RequestService: create requests and handle accept, reject, complete, and cancel.

Publishes request events; NotificationService subscribes (Observer).
Every multi-record change runs inside one database transaction.
"""
from ..domain.enums import ItemStatus, RequestStatus, RequestType
from ..domain.errors import ValidationError
from ..domain.items import FoundItem, SecondHandItem
from ..domain.requests import ClaimRequest, PurchaseRequest

PENDING, ACCEPTED = RequestStatus.PENDING, RequestStatus.ACCEPTED


class RequestService:
    def __init__(self, db, request_repo, item_repo):
        self._db = db
        self._requests = request_repo
        self._items = item_repo
        self._observers = []

    def subscribe(self, observer):
        self._observers.append(observer)

    def _publish(self, event, request, item, actor_id):
        for observer in self._observers:
            observer.on_request_event(event, request, item, actor_id)

    # ---- helpers ------------------------------------------------------------
    @staticmethod
    def _require_active(user):
        if not user.is_active():
            raise ValidationError("Your account is deactivated.")

    def _load(self, request_id):
        request = self._requests.find_by_id(request_id)
        if request is None:
            raise ValidationError("Request not found.")
        item = self._items.find_by_id(request.item_id)
        if item is None:
            raise ValidationError("Item not found.")
        return request, item

    @staticmethod
    def _require_poster(user, item):
        if item.owner_id != user.user_id:
            raise ValidationError("Only the poster can do this.")

    # ---- create -------------------------------------------------------------
    def submit_claim(self, user, item_id, proof):
        return self._submit(user, item_id, RequestType.CLAIM, proof)

    def submit_purchase(self, user, item_id):
        return self._submit(user, item_id, RequestType.PURCHASE, "")

    def _submit(self, user, item_id, request_type, proof):
        self._require_active(user)
        item = self._items.find_by_id(item_id)
        if item is None:
            raise ValidationError("Item not found.")
        expected = FoundItem if request_type is RequestType.CLAIM else SecondHandItem
        if not isinstance(item, expected):
            raise ValidationError("This item is not available for requests.")
        if item.owner_id == user.user_id:
            raise ValidationError("You cannot request your own item.")
        if not item.is_requestable():
            raise ValidationError("This item is not available for requests.")
        if request_type is RequestType.CLAIM:
            request = ClaimRequest(None, user.user_id, item_id, proof_description=proof)
        else:
            request = PurchaseRequest(None, user.user_id, item_id)
        request.validate()
        prefix = "CLM" if request_type is RequestType.CLAIM else "PUR"
        with self._db.transaction():
            request.assign_id(self._requests.next_id(prefix))
            self._requests.add(request)
            self._publish("submitted", request, item, user.user_id)
        return request

    # ---- respond ------------------------------------------------------------
    def accept(self, user, request_id, meetup_place, meetup_time):
        request, item = self._load(request_id)
        self._require_poster(user, item)
        with self._db.transaction():
            request.accept(meetup_place, meetup_time)
            item.reserve()
            others = [r for r in self._requests.find_by_item(item.item_id, [PENDING])
                      if r.request_id != request.request_id]
            for other in others:
                other.reject()
                self._requests.update(other)
            self._requests.update(request)
            self._items.update(item)
            self._publish("accepted", request, item, user.user_id)
            for other in others:
                self._publish("rejected", other, item, user.user_id)
        return request

    def reject(self, user, request_id):
        request, item = self._load(request_id)
        self._require_poster(user, item)
        with self._db.transaction():
            request.reject()
            self._requests.update(request)
            self._publish("rejected", request, item, user.user_id)
        return request

    def complete(self, user, request_id):
        request, item = self._load(request_id)
        self._require_poster(user, item)
        with self._db.transaction():
            request.complete()
            item.complete_exchange()
            self._requests.update(request)
            self._items.update(item)
            self._publish("completed", request, item, user.user_id)
        return request

    def cancel(self, user, request_id):
        request, item = self._load(request_id)
        is_requester = request.requester_id == user.user_id
        is_poster = item.owner_id == user.user_id
        if is_requester:
            pass
        elif is_poster:
            if request.status is not ACCEPTED:
                raise ValidationError("You can only cancel an accepted request.")
        else:
            raise ValidationError("You cannot cancel this request.")
        was_accepted = request.status is ACCEPTED
        with self._db.transaction():
            request.cancel()
            if was_accepted:
                item.release()
                self._items.update(item)
            self._requests.update(request)
            self._publish("cancelled", request, item, user.user_id)
        return request

    def cancel_open_requests_for_item(self, item, actor_id):
        """Used when an item is removed: cancel its Pending and Accepted requests."""
        with self._db.transaction():
            for request in self._requests.find_by_item(item.item_id, [PENDING, ACCEPTED]):
                request.cancel()
                self._requests.update(request)
                self._publish("item_removed", request, item, actor_id)

    # ---- lists --------------------------------------------------------------
    def my_requests(self, user):
        return self._requests.find_by_requester(user.user_id)

    def requests_for_my_items(self, user):
        return self._requests.find_for_owner(user.user_id)
