import os

os.environ.setdefault("JWT_SECRET", "test-secret-for-ci-only-not-for-production")
os.environ.setdefault("MAIL_SUPPRESS_SEND", "true")
