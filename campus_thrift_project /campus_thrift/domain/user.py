"""User hierarchy: User (abstract), Student, Admin."""
import hashlib
import hmac
import os
from abc import ABC, abstractmethod

from .. import config
from .enums import Role, UserStatus


def hash_password(password, salt_hex=None):
    """Return (hash_hex, salt_hex) using salted PBKDF2-HMAC-SHA256."""
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, config.PBKDF2_ITERATIONS)
    return digest.hex(), salt.hex()


class User(ABC):
    def __init__(self, user_id, name, email, password_hash, salt, status=UserStatus.ACTIVE):
        self._user_id = user_id
        self._name = name
        self._email = email
        self._password_hash = password_hash
        self._salt = salt
        self._status = status

    @property
    def user_id(self):
        return self._user_id

    @property
    def name(self):
        return self._name

    @property
    def email(self):
        return self._email

    @property
    def password_hash(self):
        return self._password_hash

    @property
    def salt(self):
        return self._salt

    @property
    def status(self):
        return self._status

    def verify_password(self, password):
        digest, _ = hash_password(password, self._salt)
        return hmac.compare_digest(digest, self._password_hash)

    def is_active(self):
        return self._status is UserStatus.ACTIVE

    def deactivate(self):
        self._status = UserStatus.DEACTIVATED

    @abstractmethod
    def role(self):
        """Return the Role of this user."""

    def as_dict(self):
        return {
            "user_id": self._user_id,
            "name": self._name,
            "email": self._email,
            "role": self.role().value,
            "status": self._status.value,
        }


class Student(User):
    def role(self):
        return Role.STUDENT

    def can_transact(self):
        return self.is_active()


class Admin(User):
    def role(self):
        return Role.ADMIN
