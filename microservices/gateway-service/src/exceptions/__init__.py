"""EXCEPTIONS (PACKAGE)
    Description: Application exceptions of the Gateway-Service microservice.
    Responsibility: Re-exports the authentication errors.
    Independence: Plain exceptions, importable from every layer.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Application exceptions
from exceptions.authentication_errors import AuthenticationError, InvalidTokenError

#endregion

__all__ = ["AuthenticationError", "InvalidTokenError"]