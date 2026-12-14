"""TESTS (CONFIGURATION AND SETTINGS)
    Description: Unit test suite for route string parsing and environment-based settings loading in Gateway-Service.
    Responsibility: Verifies `parse_routes` normalization and error handling alongside `load_settings` defaults, overrides, and validation.
    Independence: Exercises `config` functions and `Settings` directly with pytest without modifying production code.
"""

from __future__ import annotations

#region Import

# Third party
import pytest

# Configuration layer
from config import Settings, load_settings, parse_routes

#endregion

#region Test Constants

SECRET = "x" * 32

#endregion

#region Route Parsing Tests

def test_parse_routes_empty_string_gives_empty_table():
    """Ensure an empty route string produces an empty mapping."""
    assert parse_routes("") == {}


def test_parse_routes_single_entry():
    """Ensure a single valid prefix-to-URL entry is parsed into a one-item dict."""
    assert parse_routes("/api/auth=http://auth-service:8000") == {
        "/api/auth": "http://auth-service:8000"
    }


def test_parse_routes_multiple_entries_with_spaces():
    """Ensure comma-separated entries with surrounding whitespace are trimmed and parsed."""
    raw = " /api/auth=http://a:8000 , /api/other=http://b:9000 "
    assert parse_routes(raw) == {
        "/api/auth": "http://a:8000",
        "/api/other": "http://b:9000",
    }


def test_parse_routes_strips_trailing_slashes():
    """Ensure trailing slashes on route prefixes and upstream URLs are stripped."""
    assert parse_routes("/api/auth/=http://a:8000/") == {
        "/api/auth": "http://a:8000"
    }


def test_parse_routes_ignores_empty_items():
    """Ensure empty comma-delimited segments are skipped without error."""
    assert parse_routes("/api/auth=http://a:8000,,") == {
        "/api/auth": "http://a:8000"
    }


@pytest.mark.parametrize(
    "raw", ["/api/auth", "=http://a:8000", "/api/auth="]
)
def test_parse_routes_rejects_invalid_entries(raw):
    """Ensure malformed entries missing `=`, a prefix, or a URL raise `ValueError`."""
    with pytest.raises(ValueError):
        parse_routes(raw)

#endregion

#region Settings Loading Tests

def test_load_settings_defaults():
    """Ensure `load_settings` populates default values when optional variables are omitted."""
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
    """Ensure `load_settings` applies configured CORS origins, routes, and timeout."""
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
    """Ensure missing `JWT_SECRET` raises `RuntimeError`."""
    with pytest.raises(RuntimeError, match="JWT_SECRET is not set"):
        load_settings({})


def test_load_settings_rejects_short_jwt_secret():
    """Ensure a `JWT_SECRET` shorter than the minimum length raises `RuntimeError`."""
    with pytest.raises(RuntimeError, match="at least 32"):
        load_settings({"JWT_SECRET": "short"})


def test_load_settings_reads_the_internal_api_key():
    """Ensure `INTERNAL_API_KEY` from the environment is stored on `Settings`."""
    settings = load_settings({"JWT_SECRET": SECRET, "INTERNAL_API_KEY": "k" * 64})

    assert settings.internal_api_key == "k" * 64


def test_internal_api_key_is_empty_when_not_set():
    """Ensure `internal_api_key` defaults to an empty string when unset."""
    assert load_settings({"JWT_SECRET": SECRET}).internal_api_key == ""

#endregion