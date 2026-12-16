"""Time helpers. All storage is UTC; calendar rules use the workspace timezone."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def utcnow() -> datetime:
    return datetime.now(UTC)


def local_today(tz: str, now: datetime | None = None) -> date:
    return (now or utcnow()).astimezone(ZoneInfo(tz)).date()


def local_midnight_utc(day: date, tz: str) -> datetime:
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(tz)).astimezone(UTC)


def local_range_utc(start: date, end: date, tz: str) -> tuple[datetime, datetime]:
    """Inclusive local start date, exclusive at the local midnight after the end date."""
    return local_midnight_utc(start, tz), local_midnight_utc(end + timedelta(days=1), tz)
