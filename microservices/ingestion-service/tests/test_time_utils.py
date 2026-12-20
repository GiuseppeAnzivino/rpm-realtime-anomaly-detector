"""TEST SUITE (UNIT TESTS)
    Description: Tests of the shared UTC time helpers.
    Responsibility: Verifies UTC clock generation, naive-to-UTC normalization, timezone conversion and idempotency.
    Independence: Standard library only, no database or external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timedelta, timezone

# Shared utilities
from time_utils import ensure_utc, utc_now

#endregion

#region utc_now Tests

def test_utc_now_returns_timezone_aware_utc_datetime():
    """Verify that utc_now returns a timezone-aware datetime anchored to UTC."""
    now = utc_now()

    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_utc_now_matches_clock_within_tolerance():
    """Verify that utc_now stays within a small window around the current UTC clock."""
    before = datetime.now(timezone.utc)
    current = utc_now()
    after = datetime.now(timezone.utc)

    assert before <= current <= after

#endregion

#region ensure_utc Tests

def test_ensure_utc_treats_naive_datetime_as_utc():
    """Verify that naive datetimes (such as SQLite outputs) are interpreted as UTC."""
    naive = datetime(2026, 12, 20, 14, 30, 0)

    normalized = ensure_utc(naive)

    # Keep wall-clock fields intact because SQLite strips UTC tzinfo on read
    assert normalized == datetime(2026, 12, 20, 14, 30, 0, tzinfo=timezone.utc)
    assert normalized.tzinfo == timezone.utc


def test_ensure_utc_converts_non_utc_aware_datetime():
    """Verify that aware datetimes in another offset shift to the equivalent UTC instant."""
    rome_tz = timezone(timedelta(hours=1))
    local_dt = datetime(2026, 6, 15, 12, 0, 0, tzinfo=rome_tz)

    normalized = ensure_utc(local_dt)

    assert normalized == datetime(2026, 6, 15, 11, 0, 0, tzinfo=timezone.utc)
    assert normalized.utcoffset() == timedelta(0)


def test_ensure_utc_preserves_utc_datetime_and_is_idempotent():
    """Verify that UTC datetimes remain unchanged when passed again to ensure_utc."""
    utc_dt = datetime(2026, 12, 20, 15, 0, 0, tzinfo=timezone.utc)

    once = ensure_utc(utc_dt)
    twice = ensure_utc(once)

    assert once == utc_dt
    assert twice == once
    assert twice.tzinfo == timezone.utc


def test_ensure_utc_does_not_mutate_input_instance():
    """Verify that normalization does not mutate the caller's datetime object."""
    original = datetime(2026, 12, 20, 15, 0, 0)

    _ = ensure_utc(original)

    # Guard against accidental in-place replacement on the input object
    assert original.tzinfo is None

#endregion