"""BUSINESS LAYER (TIME UTILITIES)
    Description: Time helpers shared by the business services of the Auth-Service microservice.
    Responsibility: Provides the default time source and normalizes datetimes to timezone-aware UTC.
    Independence: Depends only on the standard library; the services accept any callable with the signature of utc_now, so tests can inject a fixed clock.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timezone

#endregion

#region Time Utilities

def utc_now() -> datetime:
    """
        Return the current time as a timezone-aware UTC datetime.

        Returns:
            The current UTC time.
    """
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    """
        Return the datetime as timezone-aware UTC.

        Some databases (e.g. SQLite) return naive datetimes even for
        timezone-aware columns; they are interpreted as UTC, which is how
        they are written.

        Args:
            value: The datetime to normalize.

        Returns:
            The same instant, timezone-aware.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value

#endregion