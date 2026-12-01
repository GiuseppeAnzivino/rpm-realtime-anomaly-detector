import pytest

from config import Settings, load_settings, parse_routes

SECRET = "x" * 32


def test_parse_routes_empty_string_gives_empty_table():
    assert parse_routes("") == {}


def test_parse_routes_single_entry():
    assert parse_routes("/api/auth=http://auth-service:8000") == {
        "/api/auth": "http://auth-service:8000"
    }


def test_parse_routes_multiple_entries_with_spaces():
    raw = " /api/auth=http://a:8000 , /api/other=http://b:9000 "
    assert parse_routes(raw) == {
        "/api/auth": "http://a:8000",
        "/api/other": "http://b:9000",
    }


def test_parse_routes_strips_trailing_slashes():
    assert parse_routes("/api/auth/=http://a:8000/") == {
        "/api/auth": "http://a:8000"
    }


def test_parse_routes_ignores_empty_items():
    assert parse_routes("/api/auth=http://a:8000,,") == {
        "/api/auth": "http://a:8000"
    }


@pytest.mark.parametrize(
    "raw", ["/api/auth", "=http://a:8000", "/api/auth="]
)
def test_parse_routes_rejects_invalid_entries(raw):
    with pytest.raises(ValueError):
        parse_routes(raw)


def test_load_settings_defaults():
    settings = load_settings({"JWT_SECRET": SECRET})
    assert settings == Settings(
        cors_origins=["http://localhost:5173"],
        jwt_secret=SECRET,
        routes={},
        timeout=10.0,
        internal_api_key="",
    )
    assert settings.jwt_algorithm == "HS256"


def test_load_settings_reads_environment():
    env = {
        "JWT_SECRET": SECRET,
        "CORS_ORIGINS": "http://a.com, http://b.com",
        "UPSTREAM_ROUTES": "/api/auth=http://auth-service:8000",
        "UPSTREAM_TIMEOUT": "2.5",
    }
    settings = load_settings(env)
    assert settings.cors_origins == ["http://a.com", "http://b.com"]
    assert settings.routes == {"/api/auth": "http://auth-service:8000"}
    assert settings.timeout == 2.5


def test_load_settings_requires_jwt_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET is not set"):
        load_settings({})


def test_load_settings_rejects_short_jwt_secret():
    with pytest.raises(RuntimeError, match="at least 32"):
        load_settings({"JWT_SECRET": "short"})


def test_load_settings_reads_the_internal_api_key():
    settings = load_settings({"JWT_SECRET": SECRET, "INTERNAL_API_KEY": "k" * 64})

    assert settings.internal_api_key == "k" * 64


def test_internal_api_key_is_empty_when_not_set():
    assert load_settings({"JWT_SECRET": SECRET}).internal_api_key == ""