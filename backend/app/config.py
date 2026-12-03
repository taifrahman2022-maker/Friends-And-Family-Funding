import os
from datetime import date


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL", "postgresql://faff:faff@localhost:5432/faff")
    # Render and Heroku hand out postgres:// URLs; SQLAlchemy needs postgresql://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")
    CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", FRONTEND_URL).split(",") if o.strip()]

    JWT_HOURS = int(os.environ.get("JWT_HOURS", "8"))
    INVITE_DAYS = int(os.environ.get("INVITE_DAYS", "7"))
    TIMEZONE = os.environ.get("APP_TIMEZONE", "Asia/Dhaka")

    # First month contributions are owed. Change before seeding if your group started earlier.
    CONTRIBUTION_START = date.fromisoformat(os.environ.get("CONTRIBUTION_START", "2025-05-01"))
    NORMAL_AMOUNT = os.environ.get("NORMAL_AMOUNT", "1000")
    BOOSTER_AMOUNT = os.environ.get("BOOSTER_AMOUNT", "2000")
    BOOSTER_MONTHS = os.environ.get("BOOSTER_MONTHS", "6,11")

    # The accountant may record money received only between these days of each month.
    # In shorter months the window ends on the last day.
    COLLECTION_START_DAY = int(os.environ.get("COLLECTION_START_DAY", "15"))
    COLLECTION_END_DAY = int(os.environ.get("COLLECTION_END_DAY", "30"))
    MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "50"))
    MAX_CONTENT_LENGTH = (MAX_UPLOAD_MB + 2) * 1024 * 1024
    MAX_FAILED_LOGINS = 5
    LOCKOUT_MINUTES = 15


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-that-is-long-enough-for-hs256"
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL") or "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    CONTRIBUTION_START = date(2026, 1, 1)
    FIXED_TODAY = date(2026, 6, 15)  # tests always run "in June 2026"
