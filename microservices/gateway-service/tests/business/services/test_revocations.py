"""TESTS (REVOKED USERS REGISTRY)
    Description: Unit test suite for in-memory user revocation tracking, TTL expiration, renewal, and pruning.
    Responsibility: Verifies revocation lookup, time-based expiry boundaries, re-revocation TTL extension, and cleanup of expired entries.
    Independence: Tests `RevokedUsers` with an injectable clock without modifying production code.
"""

from __future__ import annotations

#region Import

# Business layer
from business.services.revocations import RevokedUsers

#endregion

#region Revocation Behavior Tests

def test_unknown_user_is_not_revoked():
    """Ensure an unrecorded user identifier is not reported as revoked."""
    assert not RevokedUsers(ttl_seconds=60).is_revoked("u1")


def test_added_user_is_revoked():
    """Ensure a user added to the registry is immediately reported as revoked."""
    revoked = RevokedUsers(ttl_seconds=60)
    revoked.add("u1")
    assert revoked.is_revoked("u1")


def test_revocation_expires_after_the_ttl():
    """Ensure a revocation remains active before TTL and expires once TTL elapses."""
    now = [0.0]
    revoked = RevokedUsers(ttl_seconds=60, clock=lambda: now[0])
    revoked.add("u1")

    now[0] = 59.0
    assert revoked.is_revoked("u1")
    now[0] = 60.0
    assert not revoked.is_revoked("u1")


def test_adding_again_extends_the_revocation():
    """Ensure adding an already revoked user extends its expiration deadline from the new clock time."""
    now = [0.0]
    revoked = RevokedUsers(ttl_seconds=60, clock=lambda: now[0])
    revoked.add("u1")
    now[0] = 50.0
    revoked.add("u1")

    now[0] = 100.0
    assert revoked.is_revoked("u1")


def test_adding_drops_the_expired_entries():
    """Ensure calling `add` prunes previously expired revocations while keeping active ones."""
    now = [0.0]
    revoked = RevokedUsers(ttl_seconds=60, clock=lambda: now[0])
    revoked.add("old")
    now[0] = 120.0
    revoked.add("new")

    assert not revoked.is_revoked("old")
    assert revoked.is_revoked("new")

#endregion