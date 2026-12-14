"""TESTS (ACCESS POLICY AND ROUTE RULES)
    Description: Unit test suite for public route exemptions and prefix-based role authorization rules.
    Responsibility: Verifies `is_public`, `is_allowed`, `PUBLIC_ROUTES`, and `ROLE_RULES` across HTTP methods, path boundaries, roles, and internal routes.
    Independence: Tests policy evaluation functions and rule constants directly with pytest without modifying production code.
"""

from __future__ import annotations

#region Import

# Third party
import pytest

# Business layer
from business.services.auth import ROLE_ADMIN, ROLE_CLINICIAN
from business.services.policy import ROLE_RULES, PUBLIC_ROUTES, is_allowed, is_public

#endregion

#region Test Constants

RULES = {
    "/api/auth": frozenset({ROLE_ADMIN, ROLE_CLINICIAN}),
    "/api/auth/users": frozenset({ROLE_ADMIN}),
}

ADMIN_ONLY_PATHS = [
    "/api/auth/clinicians",
    "/api/auth/clinicians/3f2b1c1e-0000-0000-0000-000000000001",
    "/api/auth/clinicians/3f2b1c1e-0000-0000-0000-000000000001/revoke",
    "/api/ingestion/patients",
    "/api/ingestion/records",
]
#endregion

#region Public Route Tests

def test_login_refresh_and_logout_are_public():
    """Ensure login, refresh, and logout POST routes are public regardless of method casing."""
    assert is_public("POST", "/api/auth/login")
    assert is_public("post", "/api/auth/refresh")
    assert is_public("POST", "/api/auth/logout")


def test_other_routes_and_methods_are_not_public():
    """Ensure non-public methods or non-public routes require authentication."""
    assert not is_public("GET", "/api/auth/login")
    assert not is_public("POST", "/api/auth/users")


@pytest.mark.parametrize("path", ADMIN_ONLY_PATHS)
def test_provisioning_routes_are_not_public(path):
    """Ensure admin-only provisioning routes are not public under GET or POST."""
    assert not is_public("GET", path)
    assert not is_public("POST", path)


def test_internal_revocations_is_exempt_from_jwt_only_for_post():
    """Ensure `/internal/revocations` is marked public only for POST requests."""
    assert is_public("POST", "/internal/revocations")
    assert is_public("post", "/internal/revocations")
    assert not is_public("GET", "/internal/revocations")


def test_only_the_expected_routes_are_public():
    """Ensure `PUBLIC_ROUTES` contains the exact expected `(method, path)` pairs."""
    assert PUBLIC_ROUTES == {
        ("POST", "/api/auth/login"),
        ("POST", "/api/auth/refresh"),
        ("POST", "/api/auth/logout"),
        ("POST", "/internal/revocations"),
    }

#endregion

#region Role Authorization and Prefix Matching Tests

def test_role_listed_for_the_prefix_is_allowed():
    """Ensure a role included in the matching prefix rule is allowed access."""
    assert is_allowed(ROLE_CLINICIAN, "/api/auth/me", RULES)


def test_longest_prefix_rule_wins():
    """Ensure the most specific (longest) matching prefix rule takes precedence."""
    assert is_allowed(ROLE_ADMIN, "/api/auth/users/1", RULES)
    assert not is_allowed(ROLE_CLINICIAN, "/api/auth/users/1", RULES)


def test_path_without_rule_is_denied():
    """Ensure paths with no matching prefix rule are denied by default."""
    assert not is_allowed(ROLE_ADMIN, "/api/other", RULES)


def test_prefix_respects_segment_boundary():
    """Ensure prefix matching does not match partial path segments like `/api/authors`."""
    assert not is_allowed(ROLE_ADMIN, "/api/authors", RULES)


@pytest.mark.parametrize("path", ADMIN_ONLY_PATHS)
def test_admin_is_allowed_on_provisioning_routes(path):
    """Ensure `ROLE_ADMIN` is permitted across all clinician provisioning paths."""
    assert is_allowed(ROLE_ADMIN, path, ROLE_RULES)


@pytest.mark.parametrize("path", ADMIN_ONLY_PATHS)
def test_clinician_is_denied_on_provisioning_routes(path):
    """Ensure `ROLE_CLINICIAN` is denied across all clinician provisioning paths."""
    assert not is_allowed(ROLE_CLINICIAN, path, ROLE_RULES)


def test_unknown_role_is_denied_on_provisioning_routes():
    """Ensure unrecognized roles are denied access to provisioning routes."""
    assert not is_allowed("ROLE_SERVICE", "/api/auth/clinicians", ROLE_RULES)


def test_similar_paths_do_not_inherit_the_admin_only_rule():
    """Ensure non-matching paths like `/api/auth/clinicians-x` fall back to parent rules."""
    # they fall back to the generic /api/auth rule, which includes clinicians
    assert is_allowed(ROLE_CLINICIAN, "/api/auth/clinicians-x", ROLE_RULES)


def test_internal_path_is_not_covered_by_any_role_rule():
    """Ensure `/internal/revocations` has no role rule and denies roles via `is_allowed`."""
    # public only skips the JWT check: no role gets a rule on this path
    assert not is_allowed(ROLE_ADMIN, "/internal/revocations")
    assert not is_allowed(ROLE_CLINICIAN, "/internal/revocations")

def test_unknown_role_is_denied_on_ingestion_routes():
    """Ensure unrecognized roles are denied access to ingestion routes."""
    assert not is_allowed("ROLE_UNKNOWN", "/api/ingestion/patients", ROLE_RULES)


def test_ingestion_prefix_respects_segment_boundary():
    """Ensure `/api/ingestionx` does not inherit the `/api/ingestion` rule."""
    assert not is_allowed(ROLE_ADMIN, "/api/ingestionx", ROLE_RULES)


def test_ingestion_rule_does_not_alter_auth_rules():
    """Ensure `/api/ingestion` leaves `/api/auth` role rules unchanged."""
    assert is_allowed(ROLE_CLINICIAN, "/api/auth/me", ROLE_RULES)
    assert not is_allowed(ROLE_CLINICIAN, "/api/auth/clinicians", ROLE_RULES)

#endregion