"""SHARED UTILITIES (TIME UTILITIES)
    Description: Time helpers shared by the layers of the Ingestion-Service.
    Responsibility: Provides the current UTC time and normalizes datetimes to timezone-aware UTC.
    Independence: Standard library only, so that any layer can import it without creating dependencies between layers.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timezone

#endregion

#region Time Helpers

def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    """Return the datetime as timezone-aware UTC.

        A naive datetime, such as the ones SQLite returns, is interpreted as UTC.
        An aware datetime is returned unchanged.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)

#endregion