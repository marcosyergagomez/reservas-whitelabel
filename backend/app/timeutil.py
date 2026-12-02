"""Shared timezone helpers (UTC storage, business-local projection)."""

from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    """Clock seam for tests (min_advance / cancellation limits)."""
    return datetime.now(UTC)


def as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return dt.astimezone(UTC)


def truncate_to_minute(dt: datetime) -> datetime:
    """Drop seconds/microseconds so clients with .001 offsets still match the grid."""
    aware = as_utc(dt)
    return aware.replace(second=0, microsecond=0)
