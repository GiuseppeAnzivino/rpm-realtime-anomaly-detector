import pytest

from config import Settings, load_settings, parse_routes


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
    settings = load_settings({})
    assert settings == Settings(
        cors_origins=["http://localhost:5173"], routes={}, timeout=10.0
    )


def test_load_settings_reads_environment():
    env = {
        "CORS_ORIGINS": "http://a.com, http://b.com",
        "UPSTREAM_ROUTES": "/api/auth=http://auth-service:8000",
        "UPSTREAM_TIMEOUT": "2.5",
    }
    settings = load_settings(env)
    assert settings.cors_origins == ["http://a.com", "http://b.com"]
    assert settings.routes == {"/api/auth": "http://auth-service:8000"}
    assert settings.timeout == 2.5