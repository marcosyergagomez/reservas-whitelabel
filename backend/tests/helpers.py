"""Shared helpers for business-rule tests."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")


def next_weekday(min_days_ahead: int = 3, weekday: int | None = None) -> date:
    """Return a local Madrid calendar day far enough for min_advance_hours."""
    today = datetime.now(MADRID).date()
    candidate = today + timedelta(days=min_days_ahead)
    while True:
        if weekday is None:
            if candidate.weekday() < 5:
                return candidate
        elif candidate.weekday() == weekday:
            return candidate
        candidate += timedelta(days=1)


def madrid_to_utc(day: date, hour: int, minute: int = 0) -> datetime:
    local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=MADRID)
    return local.astimezone(UTC)
