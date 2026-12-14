"""TESTS (UPSTREAM ROUTE MATCHING)
    Description: Unit test suite for prefix-based downstream service resolution in the routing module.
    Responsibility: Verifies exact prefix matches, sub-path matches, longest-prefix precedence, segment boundaries, unmatched routes, and empty route tables.
    Independence: Tests `find_upstream` directly with pytest without modifying production code.
"""

from __future__ import annotations

#region Import

# Business layer
from business.services.routing import find_upstream

#endregion

#region Test Constants

ROUTES = {
    "/api/auth": "http://auth:8000",
    "/api/auth/admin": "http://admin:8000",
}

#endregion

#region Upstream Matching Tests

def test_find_upstream_exact_prefix():
    """Ensure an exact match with a configured route prefix returns its upstream URL."""
    assert find_upstream("/api/auth", ROUTES) == "http://auth:8000"


def test_find_upstream_sub_path():
    """Ensure a nested sub-path under a configured prefix resolves to that upstream URL."""
    assert find_upstream("/api/auth/login", ROUTES) == "http://auth:8000"


def test_find_upstream_longest_prefix_wins():
    """Ensure the longest matching prefix takes priority over shorter matching prefixes."""
    assert find_upstream("/api/auth/admin/users", ROUTES) == "http://admin:8000"


def test_find_upstream_respects_segment_boundary():
    """Ensure partial segment names like `/api/authors` do not match `/api/auth`."""
    assert find_upstream("/api/authors", ROUTES) is None


def test_find_upstream_no_match():
    """Ensure a path with no matching prefix in the routing table returns None."""
    assert find_upstream("/api/other", ROUTES) is None


def test_find_upstream_empty_table():
    """Ensure an empty routing table returns None for any input path."""
    assert find_upstream("/api/auth", {}) is None

#endregion