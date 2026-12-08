"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for verifying the authentication-related exceptions of the Auth-Service microservice.
    Responsibility: Ensures that the authentication exceptions inherit from AuthenticationError, that the family is independent from DataLayerError and that custom messages are preserved.
    Independence: Uses pytest to validate exception behavior without requiring database interactions or dependencies on other application components.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party testing import
import pytest

# Internal application import
from exceptions import (
    AuthenticationError,
    DataLayerError,
    InvalidCredentialsError,
    InvalidTokenError,
)

#endregion

#region Exception Hierarchy Tests

def test_authentication_error_is_an_exception():
    """
        Verify that AuthenticationError inherits from the built-in Exception class.

        Asserts:
            AuthenticationError is a subclass of Exception.
    """
    assert issubclass(AuthenticationError, Exception)


@pytest.mark.parametrize(
    "error_class",
    [InvalidCredentialsError, InvalidTokenError],
)
def test_specific_errors_are_authentication_errors(error_class):
    """
        Verify that specific authentication exceptions inherit from AuthenticationError.

        Args:
            error_class: The exception class whose inheritance is being checked.

        Asserts:
            The specified exception class is a subclass of AuthenticationError.
    """
    assert issubclass(error_class, AuthenticationError)


def test_authentication_and_data_layer_errors_are_independent():
    """
        Verify that the authentication and data-layer hierarchies do not overlap.

        Asserts:
            Neither base class is a subclass of the other, so handling one
            family never swallows the other.
    """
    assert not issubclass(AuthenticationError, DataLayerError)
    assert not issubclass(DataLayerError, AuthenticationError)


#endregion

#region Exception Message Tests

@pytest.mark.parametrize(
    "error_class, message",
    [
        (AuthenticationError, "authentication failed"),
        (InvalidCredentialsError, "Invalid credentials"),
        (InvalidTokenError, "Invalid or expired token"),
    ],
)
def test_errors_keep_their_message(error_class, message):
    """
        Verify that custom exception messages are preserved upon instantiation.

        Args:
            error_class: The exception class under test.
            message: The message passed to the exception.

        Asserts:
            The string representation matches the message provided.
    """
    assert str(error_class(message)) == message


#endregion