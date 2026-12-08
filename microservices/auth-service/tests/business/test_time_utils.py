"""TEST SUITE (UNIT TESTS)
    Description: Tests of the time helpers of the business layer.
    Responsibility: Verifies that utc_now returns aware UTC datetimes and that ensure_utc normalizes naive ones.
    Independence: Pure functions, no fixtures or database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timedelta, timezone

# Business layer
from business.time_utils import ensure_utc, utc_now

#endregion

#region utc_now

def test_utc_now_is_timezone_aware_utc():
    """Verify that the current time is timezone-aware with a zero UTC offset."""
    value = utc_now()

    assert value.tzinfo is not None
    assert value.utcoffset() == timedelta(0)


def test_utc_now_returns_the_current_time():
    """Verify that the returned value lies between two readings of the system clock."""
    before = datetime.now(timezone.utc)
    value = utc_now()
    after = datetime.now(timezone.utc)

    assert before <= value <= after

#endregion

#region ensure_utc

def test_ensure_utc_interprets_naive_datetime_as_utc():
    """Verify that a naive datetime becomes UTC-aware keeping the same date and time values."""
    naive = datetime(2026, 1, 1, 12, 30)

    result = ensure_utc(naive)

    assert result.tzinfo == timezone.utc
    assert result.replace(tzinfo=None) == naive


def test_ensure_utc_leaves_aware_datetime_untouched():
    """Verify that an already aware datetime is returned as the same object."""
    aware = datetime(2026, 1, 1, 12, 30, tzinfo=timezone(timedelta(hours=2)))

    result = ensure_utc(aware)

    assert result is aware


def test_ensure_utc_makes_naive_and_aware_values_comparable():
    """Verify that a normalised naive value can be compared with the current time without errors."""
    naive = datetime(2026, 1, 1, 12, 30)

    assert ensure_utc(naive) <= utc_now()

#endregion
