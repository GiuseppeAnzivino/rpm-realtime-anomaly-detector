"""TEST SUITE (UNIT TESTS)
    Description: Tests of the authentication errors.
    Responsibility: Verifies the hierarchy of the errors and that they carry their message.
    Independence: No dependencies.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Application exceptions
from exceptions.authentication_errors import AuthenticationError, InvalidTokenError

#endregion

#region Hierarchy Tests

def test_authentication_error_is_an_exception():
    """Verify that the base class derives from Exception."""
    assert issubclass(AuthenticationError, Exception)


def test_invalid_token_error_is_an_authentication_error():
    """Verify that an invalid token is an authentication error."""
    assert issubclass(InvalidTokenError, AuthenticationError)


def test_authentication_error_is_not_an_invalid_token_error():
    """Verify that the base class is not itself an invalid token error."""
    assert not issubclass(AuthenticationError, InvalidTokenError)

#endregion

#region Behaviour Tests

def test_invalid_token_error_can_be_caught_as_the_base_error():
    """Verify that catching the base class also catches an invalid token error."""
    with pytest.raises(AuthenticationError):
        raise InvalidTokenError("Token expired")


def test_invalid_token_error_keeps_its_message():
    """Verify that the message given to the error is preserved."""
    assert str(InvalidTokenError("Unknown role")) == "Unknown role"

#endregion