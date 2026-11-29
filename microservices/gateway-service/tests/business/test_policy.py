import pytest

from business.auth import ROLE_ADMIN, ROLE_CLINICIAN
from business.policy import ROLE_RULES, is_allowed, is_public

RULES = {
    "/api/auth": frozenset({ROLE_ADMIN, ROLE_CLINICIAN}),
    "/api/auth/users": frozenset({ROLE_ADMIN}),
}

ADMIN_ONLY_PATHS = [
    "/api/auth/clinicians",
    "/api/auth/clinicians/3f2b1c1e-0000-0000-0000-000000000001",
    "/api/auth/clinicians/3f2b1c1e-0000-0000-0000-000000000001/revoke",
    "/api/auth/clinicians/purge",
    "/api/auth/settings/retention",
]


def test_login_refresh_and_logout_are_public():
    assert is_public("POST", "/api/auth/login")
    assert is_public("post", "/api/auth/refresh")
    assert is_public("POST", "/api/auth/logout")


def test_other_routes_and_methods_are_not_public():
    assert not is_public("GET", "/api/auth/login")
    assert not is_public("POST", "/api/auth/users")


def test_role_listed_for_the_prefix_is_allowed():
    assert is_allowed(ROLE_CLINICIAN, "/api/auth/me", RULES)


def test_longest_prefix_rule_wins():
    assert is_allowed(ROLE_ADMIN, "/api/auth/users/1", RULES)
    assert not is_allowed(ROLE_CLINICIAN, "/api/auth/users/1", RULES)


def test_path_without_rule_is_denied():
    assert not is_allowed(ROLE_ADMIN, "/api/other", RULES)


def test_prefix_respects_segment_boundary():
    assert not is_allowed(ROLE_ADMIN, "/api/authors", RULES)


@pytest.mark.parametrize("path", ADMIN_ONLY_PATHS)
def test_admin_is_allowed_on_provisioning_routes(path):
    assert is_allowed(ROLE_ADMIN, path, ROLE_RULES)


@pytest.mark.parametrize("path", ADMIN_ONLY_PATHS)
def test_clinician_is_denied_on_provisioning_routes(path):
    assert not is_allowed(ROLE_CLINICIAN, path, ROLE_RULES)


def test_unknown_role_is_denied_on_provisioning_routes():
    assert not is_allowed("ROLE_SERVICE", "/api/auth/clinicians", ROLE_RULES)


def test_similar_paths_do_not_inherit_the_admin_only_rule():
    # they fall back to the generic /api/auth rule, which includes clinicians
    assert is_allowed(ROLE_CLINICIAN, "/api/auth/clinicians-x", ROLE_RULES)
    assert is_allowed(ROLE_CLINICIAN, "/api/auth/settingsx", ROLE_RULES)


@pytest.mark.parametrize("path", ADMIN_ONLY_PATHS)
def test_provisioning_routes_are_not_public(path):
    assert not is_public("GET", path)
    assert not is_public("POST", path)