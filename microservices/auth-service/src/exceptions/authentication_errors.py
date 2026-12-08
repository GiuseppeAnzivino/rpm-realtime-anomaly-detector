"""APPLICATION EXCEPTIONS (AUTHENTICATION)
    Description: Definition of the authentication-related exceptions of the Auth-Service microservice.
    Responsibilities: Represents the failures that can occur during login and access token validation.
    Independence: Contains no reference to the persistence layer or to the web framework, so any layer can handle these errors.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Base Authentication-relates exception

class AuthenticationError(Exception):
    """
        Base exception for authentication failures.

        Allows the upper layers to handle every authentication error in a single
        place, without listing each specific exception.
    """

#endregion

#region Authentication-related exceptions

class InvalidCredentialsError(AuthenticationError):
    """
        Raised when a login attempt fails.

        The message never reveals whether the email or the password was wrong,
        nor whether the account exists or is disabled.
    """


class InvalidTokenError(AuthenticationError):
    """
        Raised when an access token is malformed, expired, forged or of the wrong type.
    """


#endregion