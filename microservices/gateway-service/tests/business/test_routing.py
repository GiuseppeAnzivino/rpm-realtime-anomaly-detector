from business.routing import find_upstream

ROUTES = {
    "/api/auth": "http://auth:8000",
    "/api/auth/admin": "http://admin:8000",
}


def test_find_upstream_exact_prefix():
    assert find_upstream("/api/auth", ROUTES) == "http://auth:8000"


def test_find_upstream_sub_path():
    assert find_upstream("/api/auth/login", ROUTES) == "http://auth:8000"


def test_find_upstream_longest_prefix_wins():
    assert find_upstream("/api/auth/admin/users", ROUTES) == "http://admin:8000"


def test_find_upstream_respects_segment_boundary():
    assert find_upstream("/api/authors", ROUTES) is None


def test_find_upstream_no_match():
    assert find_upstream("/api/other", ROUTES) is None


def test_find_upstream_empty_table():
    assert find_upstream("/api/auth", {}) is None