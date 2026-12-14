"""EXCEPTIONS (AUTHENTICATION ERRORS)
    Description: Errors raised when the identity of a caller cannot be established.
    Responsibility: Defines the base error of the authentication failures and the specific error for an unacceptable access token.
    Independence: Plain exceptions, importable from every layer.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Authentication Errors

class AuthenticationError(Exception):
    """Base class of the errors raised when a caller cannot be authenticated."""


class InvalidTokenError(AuthenticationError):
    """The token is missing, malformed, expired, forged or of the wrong type."""

#endregion