"""TESTS (JWT ACCESS TOKEN VALIDATION)
    Description: Unit test suite for access token signature verification, claim validation, role mapping, and Caller extraction.
    Responsibility: Verifies valid admin and clinician tokens, expiration and signature rejection, required claims, token type and role checks, and expiry exposure.
    Independence: Tests `validate_access_token` and `business.auth` types directly using PyJWT and pytest fixtures without modifying production code.
"""

from __future__ import annotations

#region Import

# Standard library
from datetime import datetime, timedelta, timezone

# Third party
import jwt
import pytest

# Business layer
from business.models import Caller
from business.services.auth import ROLE_ADMIN, ROLE_CLINICIAN, validate_access_token

# Application exceptions
from exceptions import InvalidTokenError

#endregion

#region Test Constants

SECRET = "x" * 32

#endregion

#region Fixtures

@pytest.fixture(name="make_token")
def fixture_make_token():
    """Provide a factory that encodes signed JWT access tokens with customizable claims."""
    def make(secret=SECRET, **overrides):
        now = datetime.now(timezone.utc)
        claims = {
            "sub": "42",
            "role": "admin",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=15),
        }
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, secret, algorithm="HS256")

    return make

#endregion

#region Valid Token Tests

def test_valid_admin_token_returns_the_caller(make_token):
    """Ensure a valid admin access token returns a Caller with expected ID and role."""
    caller = validate_access_token(make_token(), SECRET)

    assert caller.user_id == "42"
    assert caller.role == ROLE_ADMIN


def test_valid_clinician_token_maps_the_role(make_token):
    """Ensure a valid clinician token maps its claim to `ROLE_CLINICIAN`."""
    caller = validate_access_token(make_token(role="clinician"), SECRET)
    assert caller.role == ROLE_CLINICIAN


def test_caller_exposes_the_token_expiry(make_token):
    """Ensure `Caller.exp` exposes the token expiration timestamp in seconds."""
    expires = datetime.now(timezone.utc) + timedelta(minutes=15)

    caller = validate_access_token(make_token(exp=expires), SECRET)

    # exp is stored in whole seconds
    assert caller.exp == int(expires.timestamp())

#endregion

#region Invalid Token and Claim Tests

def test_expired_token_is_rejected(make_token):
    """Ensure an expired token raises `InvalidTokenError`."""
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(exp=past), SECRET)


def test_token_signed_with_another_secret_is_rejected(make_token):
    """Ensure a token signed with a different secret raises `InvalidTokenError`."""
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(secret="y" * 32), SECRET)


def test_token_without_expiry_is_rejected(make_token):
    """Ensure a token missing the `exp` claim raises `InvalidTokenError`."""
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(exp=None), SECRET)


def test_token_without_subject_is_rejected(make_token):
    """Ensure a token missing the `sub` claim raises `InvalidTokenError`."""
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(sub=None), SECRET)


def test_wrong_token_type_is_rejected(make_token):
    """Ensure a non-access token type fails with `InvalidTokenError`."""
    with pytest.raises(InvalidTokenError, match="Wrong token type"):
        validate_access_token(make_token(type="refresh"), SECRET)


def test_unknown_role_is_rejected(make_token):
    """Ensure an unrecognized role claim fails with `InvalidTokenError`."""
    with pytest.raises(InvalidTokenError, match="Unknown role"):
        validate_access_token(make_token(role="nurse"), SECRET)


def test_malformed_token_is_rejected():
    """Ensure a non-JWT string raises `InvalidTokenError`."""
    with pytest.raises(InvalidTokenError):
        validate_access_token("not-a-token", SECRET)


def test_token_with_none_algorithm_is_rejected():
    """Ensure an unsigned `none`-algorithm token is rejected with `InvalidTokenError`."""
    forged = jwt.encode({"sub": "1", "role": "admin", "type": "access"}, None, algorithm="none")
    with pytest.raises(InvalidTokenError):
        validate_access_token(forged, SECRET)

#endregion