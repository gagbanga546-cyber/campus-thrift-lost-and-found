"""Repository interfaces. Services depend on these, not on SQLite (Dependency Inversion)."""
from abc import ABC, abstractmethod


class UserRepository(ABC):
    @abstractmethod
    def next_id(self, prefix): ...

    @abstractmethod
    def add(self, user): ...

    @abstractmethod
    def update(self, user): ...

    @abstractmethod
    def find_by_id(self, user_id): ...

    @abstractmethod
    def find_by_email(self, email): ...

    @abstractmethod
    def list_all(self): ...


class ItemRepository(ABC):
    @abstractmethod
    def next_id(self, prefix): ...

    @abstractmethod
    def add(self, item): ...

    @abstractmethod
    def update(self, item): ...

    @abstractmethod
    def find_by_id(self, item_id): ...

    @abstractmethod
    def find_by_owner(self, owner_id): ...

    @abstractmethod
    def find_searchable(self): ...

    @abstractmethod
    def find_available_found(self, category): ...

    @abstractmethod
    def find_open_lost(self, category): ...


class RequestRepository(ABC):
    @abstractmethod
    def next_id(self, prefix): ...

    @abstractmethod
    def add(self, request): ...

    @abstractmethod
    def update(self, request): ...

    @abstractmethod
    def find_by_id(self, request_id): ...

    @abstractmethod
    def find_by_requester(self, requester_id): ...

    @abstractmethod
    def find_by_item(self, item_id, statuses=None): ...

    @abstractmethod
    def find_for_owner(self, owner_id): ...


class NotificationRepository(ABC):
    @abstractmethod
    def next_id(self, prefix): ...

    @abstractmethod
    def add(self, notification): ...

    @abstractmethod
    def update(self, notification): ...

    @abstractmethod
    def find_by_id(self, notification_id): ...

    @abstractmethod
    def find_by_recipient(self, recipient_id): ...

    @abstractmethod
    def count_unread(self, recipient_id): ...
