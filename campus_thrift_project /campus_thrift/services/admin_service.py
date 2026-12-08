"""AdminService: deactivate accounts and remove posts."""
from ..domain.enums import Role
from ..domain.errors import ValidationError


class AdminService:
    def __init__(self, db, user_repo, item_repo, request_service):
        self._db = db
        self._users = user_repo
        self._items = item_repo
        self._requests = request_service

    def list_accounts(self):
        return self._users.list_all()

    def deactivate_user(self, user_id):
        user = self._users.find_by_id(user_id)
        if user is None:
            raise ValidationError("User not found.")
        if user.role() is Role.ADMIN:
            raise ValidationError("Admin accounts cannot be deactivated.")
        user.deactivate()
        self._users.update(user)
        return user

    def list_posts(self):
        return self._items.find_searchable()

    def remove_item(self, admin_id, item_id):
        item = self._items.find_by_id(item_id)
        if item is None:
            raise ValidationError("Item not found.")
        with self._db.transaction():
            item.remove(force=True)     # admins may remove a Reserved item
            self._items.update(item)
            self._requests.cancel_open_requests_for_item(item, admin_id)
        return item
