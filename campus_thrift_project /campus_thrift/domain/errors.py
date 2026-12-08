class ValidationError(Exception):
    """Raised when a business rule is broken. The message is safe to show to the user."""
