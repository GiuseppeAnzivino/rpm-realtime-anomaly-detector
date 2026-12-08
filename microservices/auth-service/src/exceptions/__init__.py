"""APPLICATION EXCEPTIONS (PACKAGE)
    Description: Groups the application-level exceptions of the Auth-Service microservice.
    Responsibilities: Re-exports the exception classes so that every layer can import them from a single location.
    Independence: Contains no logic of its own and depends on none of the application layers, so data, business and api can all import it without creating cycles.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from exceptions.authentication_errors import (
    AuthenticationError,
    InvalidCredentialsError,
    InvalidTokenError,
)
from exceptions.data_layer_errors import (
    AccountRevokedError,
    AccountNotRevokedError,
    DataLayerError,
    DuplicateEmailError,
    UserNotFoundError,
)

#endregion

__all__ = [
    "AccountRevokedError",
    "AccountNotRevokedError",
    "AuthenticationError",
    "DataLayerError",
    "DuplicateEmailError",
    "InvalidCredentialsError",
    "InvalidTokenError",
    "UserNotFoundError",
]