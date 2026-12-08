"""APPLICATION EXCEPTIONS (DATA LAYER)
    Description: Definition of the data-layer exceptions of the Auth-Service microservice.
    Responsibilities: Provides the base exception for data-access failures and the conflicts and missing-resource conditions that can occur while creating, retrieving or editing user accounts.
    Independence: Abstraction of errors originating from lower layers, avoiding direct dependencies on persistence-specific implementations.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Base data-layer exception

class DataLayerError(Exception):
    """
        Base exception for data-access failures handled by the business layer.

        Provides an abstraction for persistence-related errors, preventing upper
        layers from depending on database or ORM-specific exception types.
    """

#endregion

#region User-related exceptions

class DuplicateEmailError(DataLayerError):
    """
        Raised when a user cannot be created because the email already exists.

        Represents a conflict caused by an email address that is already
        associated with an existing user.
    """


class UserNotFoundError(DataLayerError):
    """
        Raised when a requested user does not exist.

        Indicates that an operation references a user ID for which no
        corresponding user can be found.
    """


class AccountRevokedError(DataLayerError):
    """
        Raised when an operation is not allowed because the account was revoked.

        A revoked account is waiting to be purged, so it can no longer be edited.
    """

class AccountNotRevokedError(DataLayerError):
    """Raised when an operation requires a revoked account but the account is still active."""

#endregion