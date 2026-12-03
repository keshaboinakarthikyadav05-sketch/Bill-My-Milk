from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

BUSINESS_TZ_NAME = "Asia/Kolkata"
BUSINESS_TZ = ZoneInfo(BUSINESS_TZ_NAME)


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def business_now() -> datetime:
    """Return current datetime in Asia/Kolkata timezone."""
    return utc_now().astimezone(BUSINESS_TZ)


def business_today() -> date:
    """Return current calendar date in Asia/Kolkata timezone."""
    return business_now().date()


def to_business_dt(dt: datetime | None) -> datetime | None:
    """Convert a UTC (or naive treated as UTC) datetime to Asia/Kolkata."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(BUSINESS_TZ)


def format_business_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    converted = to_business_dt(dt)
    return converted.isoformat() if converted else None
