from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import current_app


def today() -> date:
    """Today's date in the group's timezone (Asia/Dhaka by default)."""
    fixed = current_app.config.get("FIXED_TODAY")  # tests only
    if fixed:
        return fixed
    return datetime.now(ZoneInfo(current_app.config["TIMEZONE"])).date()


def current_month() -> date:
    t = today()
    return date(t.year, t.month, 1)


def parse_month(value: str) -> date:
    """'2026-05' -> date(2026, 5, 1)"""
    year, month = value.split("-")[:2]
    return date(int(year), int(month), 1)
