"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for verifying the data-layer exceptions of the Auth-Service microservice.
    Responsibility: Ensures that DataLayerError derives from the built-in Exception class, that the user exceptions inherit from DataLayerError and that custom messages are preserved, including the one raised for revoked accounts.
    Independence: Uses pytest to validate exception behavior without requiring database interactions or dependencies on other application components.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party testing import
import pytest

# Internal application import
from exceptions import (
    AccountRevokedError,
    AccountNotRevokedError,
    DataLayerError,
    DuplicateEmailError,
    UserNotFoundError,
)

#endregion

#region Exception Hierarchy Tests

def test_data_layer_error_is_an_exception():
    """
        Verify that DataLayerError inherits from the built-in Exception class.

        Asserts:
            DataLayerError is a subclass of Exception.
    """
    assert issubclass(DataLayerError, Exception)


@pytest.mark.parametrize(
    "error_class",
    [DuplicateEmailError, UserNotFoundError, AccountRevokedError, AccountNotRevokedError],
)
def test_specific_errors_are_data_layer_errors(error_class):
    """
        Verify that specific persistence exceptions inherit from DataLayerError.

        Args:
            error_class: The exception class whose inheritance is being checked.

        Asserts:
            The specified exception class is a subclass of DataLayerError.
    """
    assert issubclass(error_class, DataLayerError)


#endregion

#region Exception Message Tests

@pytest.mark.parametrize(
    "error_class, message",
    [
        (DataLayerError, "database unavailable"),
        (UserNotFoundError, "No user with id 42"),
        (DuplicateEmailError, "A user with this email already exists"),
        (AccountRevokedError, "The account has been revoked"),
        (AccountNotRevokedError, "The account must be revoked before it can be deleted"),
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