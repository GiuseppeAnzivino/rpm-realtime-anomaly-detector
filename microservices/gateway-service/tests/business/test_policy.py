from business.auth import ROLE_ADMIN, ROLE_CLINICIAN
from business.policy import is_allowed, is_public

RULES = {
    "/api/auth": frozenset({ROLE_ADMIN, ROLE_CLINICIAN}),
    "/api/auth/users": frozenset({ROLE_ADMIN}),
}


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