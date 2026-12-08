"""AuthService: register, log in, log out, and track the current session."""
import re

from .. import config
from ..domain.enums import Role
from ..domain.errors import ValidationError
from ..domain.user import Admin, Student, hash_password

_EMAIL_FORMAT = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _require(value, field):
    text = "" if value is None else str(value).strip()
    if not text:
        raise ValidationError(f"{field} is required.")
    return text


class AuthService:
    def __init__(self, user_repo):
        self._users = user_repo
        self._current_id = None

    # ---- registration -------------------------------------------------------
    def register(self, name, email, password):
        name = _require(name, "Name")
        email = _require(email, "Email").lower()
        if not password:
            raise ValidationError("Password is required.")
        if not _EMAIL_FORMAT.match(email) or not email.endswith("@" + config.CAMPUS_EMAIL_DOMAIN):
            raise ValidationError("Please use your campus email address.")
        if len(password) < config.MIN_PASSWORD_LENGTH:
            raise ValidationError(f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")
        if self._users.find_by_email(email) is not None:
            raise ValidationError("An account with this email already exists.")
        password_hash, salt = hash_password(password)
        student = Student(self._users.next_id("STU"), name, email, password_hash, salt)
        self._users.add(student)
        return student

    def create_admin(self, name, email, password):
        """Admin accounts are created in advance (not through the student menu)."""
        name = _require(name, "Name")
        email = _require(email, "Email").lower()
        if len(password or "") < config.MIN_PASSWORD_LENGTH:
            raise ValidationError(f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")
        if self._users.find_by_email(email) is not None:
            raise ValidationError("An account with this email already exists.")
        password_hash, salt = hash_password(password)
        admin = Admin(self._users.next_id("ADM"), name, email, password_hash, salt)
        self._users.add(admin)
        return admin

    # ---- session ------------------------------------------------------------
    def login(self, email, password):
        user = self._users.find_by_email((email or "").strip().lower())
        if user is None or not user.verify_password(password or ""):
            raise ValidationError("Invalid email or password.")
        if not user.is_active():
            raise ValidationError("This account has been deactivated.")
        self._current_id = user.user_id
        return user

    def logout(self):
        self._current_id = None

    def current_user(self):
        """The logged-in user, reloaded so a deactivation takes effect immediately."""
        if self._current_id is None:
            return None
        user = self._users.find_by_id(self._current_id)
        if user is None or not user.is_active():
            self._current_id = None
            return None
        return user

    def require_login(self):
        user = self.current_user()
        if user is None:
            raise ValidationError("Please log in first.")
        return user

    def require_student(self):
        user = self.require_login()
        if user.role() is not Role.STUDENT:
            raise ValidationError("Only students can do this.")
        return user

    def require_admin(self):
        user = self.require_login()
        if user.role() is not Role.ADMIN:
            raise ValidationError("Admin access required.")
        return user
