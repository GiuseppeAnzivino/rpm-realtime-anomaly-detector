from datetime import datetime, timedelta, timezone

import jwt
import pytest

from business.auth import (
    ROLE_ADMIN,
    ROLE_CLINICIAN,
    Caller,
    InvalidTokenError,
    validate_access_token,
)

SECRET = "x" * 32


@pytest.fixture(name="make_token")
def fixture_make_token():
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


def test_valid_admin_token_returns_the_caller(make_token):
    caller = validate_access_token(make_token(), SECRET)

    assert caller.user_id == "42"
    assert caller.role == ROLE_ADMIN


def test_valid_clinician_token_maps_the_role(make_token):
    caller = validate_access_token(make_token(role="clinician"), SECRET)
    assert caller.role == ROLE_CLINICIAN


def test_expired_token_is_rejected(make_token):
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(exp=past), SECRET)


def test_token_signed_with_another_secret_is_rejected(make_token):
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(secret="y" * 32), SECRET)


def test_token_without_expiry_is_rejected(make_token):
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(exp=None), SECRET)


def test_token_without_subject_is_rejected(make_token):
    with pytest.raises(InvalidTokenError):
        validate_access_token(make_token(sub=None), SECRET)


def test_wrong_token_type_is_rejected(make_token):
    with pytest.raises(InvalidTokenError, match="Wrong token type"):
        validate_access_token(make_token(type="refresh"), SECRET)


def test_unknown_role_is_rejected(make_token):
    with pytest.raises(InvalidTokenError, match="Unknown role"):
        validate_access_token(make_token(role="nurse"), SECRET)


def test_malformed_token_is_rejected():
    with pytest.raises(InvalidTokenError):
        validate_access_token("not-a-token", SECRET)


def test_token_with_none_algorithm_is_rejected():
    forged = jwt.encode({"sub": "1", "role": "admin", "type": "access"}, None, algorithm="none")
    with pytest.raises(InvalidTokenError):
        validate_access_token(forged, SECRET)

def test_caller_exposes_the_token_expiry(make_token):
    expires = datetime.now(timezone.utc) + timedelta(minutes=15)

    caller = validate_access_token(make_token(exp=expires), SECRET)

    # exp is stored in whole seconds
    assert caller.exp == int(expires.timestamp())