"""TESTS (CONFIGURATION AND SETTINGS)
    Description: Unit test suite for route string parsing and environment-based settings loading in Gateway-Service.
    Responsibility: Verifies `parse_routes` normalization and error handling alongside `load_settings` defaults, overrides, and validation.
    Independence: Exercises `config` functions and `Settings` directly with pytest without modifying production code.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
import pytest

# Configuration layer
from config import Settings, load_settings, parse_routes

# endregion

# region Test Constants

SECRET = "x" * 32
INTERNAL_KEY = "k" * 64
INGESTION_INTERNAL_KEY = "i" * 64

# endregion

# region Fixtures


@pytest.fixture(name="valid_env")
def fixture_valid_env():
    """Provide the smallest environment that `load_settings` accepts."""
    return {"JWT_SECRET": SECRET, "INTERNAL_API_KEY": INTERNAL_KEY}


# endregion

# region Route Parsing Tests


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


# endregion

# region Settings Loading Tests


def test_load_settings_defaults(valid_env):
    """Ensure `load_settings` populates default values when optional variables are omitted."""
    settings = load_settings(valid_env)
    assert settings == Settings(
        cors_origins=["http://localhost:5173"],
        jwt_secret=SECRET,
        routes={},
        timeout=10.0,
        internal_api_key=INTERNAL_KEY,
        ingestion_internal_api_key="",
        access_token_ttl=15 * 60,
    )
    assert settings.jwt_algorithm == "HS256"


def test_load_settings_reads_environment(valid_env):
    """Ensure `load_settings` applies configured CORS origins, routes, and timeout."""
    env = {
        **valid_env,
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


def test_load_settings_reads_the_internal_api_key(valid_env):
    """Ensure `INTERNAL_API_KEY` from the environment is stored on `Settings`."""
    assert load_settings(valid_env).internal_api_key == INTERNAL_KEY


@pytest.mark.parametrize("key", [None, "", "   "], ids=["missing", "empty", "blank"])
def test_load_settings_requires_the_internal_api_key(valid_env, key):
    """Ensure a missing, empty or blank `INTERNAL_API_KEY` raises `RuntimeError`."""
    env = {k: v for k, v in valid_env.items() if k != "INTERNAL_API_KEY"}
    if key is not None:
        env["INTERNAL_API_KEY"] = key

    with pytest.raises(RuntimeError, match="INTERNAL_API_KEY is not set"):
        load_settings(env)


def test_load_settings_reads_and_strips_ingestion_internal_api_key(valid_env):
    """Ensure `INGESTION_INTERNAL_API_KEY` is trimmed and stored on `Settings`."""
    settings = load_settings(
        {**valid_env, "INGESTION_INTERNAL_API_KEY": f"  {INGESTION_INTERNAL_KEY}  "}
    )

    assert settings.ingestion_internal_api_key == INGESTION_INTERNAL_KEY


def test_load_settings_reads_the_access_token_ttl(valid_env):
    """Ensure `ACCESS_TOKEN_TTL` from the environment is stored on `Settings`."""
    settings = load_settings({**valid_env, "ACCESS_TOKEN_TTL": "1800"})

    assert settings.access_token_ttl == 1800.0


@pytest.mark.parametrize("name", ["ACCESS_TOKEN_TTL", "UPSTREAM_TIMEOUT"])
@pytest.mark.parametrize(
    "value",
    ["0", "-1", "inf", "-inf", "nan", "abc", ""],
    ids=["zero", "negative", "inf", "minus-inf", "nan", "text", "empty"],
)
def test_load_settings_rejects_invalid_numbers(valid_env, name, value):
    """Ensure non-positive, non-finite or non-numeric values raise `ValueError` naming the variable."""
    with pytest.raises(ValueError, match=name):
        load_settings({**valid_env, name: value})


# endregion
