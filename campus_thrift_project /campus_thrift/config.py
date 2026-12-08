"""Settings kept in one place so they are easy to change."""

DB_PATH = "campus.db"

# Students must register with an address at this domain .
CAMPUS_EMAIL_DOMAIN = "student.sfbu.edu"

MIN_PASSWORD_LENGTH = 8
PBKDF2_ITERATIONS = 100_000

# Match suggestions
MAX_SUGGESTIONS = 10
MIN_SCORE_TO_NOTIFY = 2      # reverse matching: notify only on a keyword or location match

# Extension beyond the design doc: when a found item is posted, notify owners of matching lost reports.
ENABLE_REVERSE_MATCHING = True
