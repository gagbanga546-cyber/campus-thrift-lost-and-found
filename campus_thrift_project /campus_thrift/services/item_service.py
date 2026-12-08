"""ItemService: create, edit, close, and remove items (uses ItemFactory)."""
from ..domain.enums import ItemType
from ..domain.errors import ValidationError
from ..domain.items import ItemFactory, LostItem

_PREFIX = {ItemType.LOST: "LST", ItemType.FOUND: "FND", ItemType.SECONDHAND: "SEC"}


class ItemService:
    def __init__(self, db, item_repo, request_service):
        self._db = db
        self._items = item_repo
        self._requests = request_service

    @staticmethod
    def _require_active(user):
        if not user.is_active():
            raise ValidationError("Your account is deactivated.")

    def _create(self, item_type, owner, **fields):
        self._require_active(owner)
        item = ItemFactory.create(item_type, None, owner.user_id, **fields)
        item.assign_id(self._items.next_id(_PREFIX[item_type]))
        self._items.add(item)
        return item

    def create_lost_item(self, owner, title, category, description, keywords, location, event_date):
        return self._create(ItemType.LOST, owner, title=title, category=category,
                            description=description, keywords=keywords, location=location,
                            event_date=event_date)

    def create_found_item(self, owner, title, category, description, keywords, location, event_date):
        return self._create(ItemType.FOUND, owner, title=title, category=category,
                            description=description, keywords=keywords, location=location,
                            event_date=event_date)

    def create_listing(self, owner, title, category, condition, price, description="",
                       keywords="", location="", event_date=None):
        return self._create(ItemType.SECONDHAND, owner, title=title, category=category,
                            description=description, keywords=keywords, location=location,
                            event_date=event_date, condition=condition, price=price)

    # ---- helpers ------------------------------------------------------------
    def get_item(self, item_id):
        item = self._items.find_by_id(item_id)
        if item is None:
            raise ValidationError("Item not found.")
        return item

    def _owned(self, user, item_id):
        self._require_active(user)
        item = self.get_item(item_id)
        if item.owner_id != user.user_id:
            raise ValidationError("You can only change your own posts.")
        return item

    # ---- manage my posts (UC-14) -------------------------------------------
    def my_posts(self, user):
        return self._items.find_by_owner(user.user_id)

    def edit_item(self, user, item_id, **fields):
        item = self._owned(user, item_id)
        item.update_details(**fields)
        self._items.update(item)
        return item

    def close_item(self, user, item_id):
        item = self._owned(user, item_id)
        if not isinstance(item, LostItem):
            raise ValidationError("Only lost reports can be closed.")
        item.close()
        self._items.update(item)
        return item

    def remove_item(self, user, item_id):
        item = self._owned(user, item_id)
        with self._db.transaction():
            item.remove()
            self._items.update(item)
            self._requests.cancel_open_requests_for_item(item, user.user_id)
        return item
