"""BUSINESS LAYER (LOGIN RESULT)
    Description: Result type returned by the authentication use cases of the Auth-Service microservice.
    Responsibility: Carries the tokens issued by a successful login or refresh from the service to its caller.
    Independence: Plain dataclass with no dependencies; it is not an HTTP schema, the api layer converts it into its own response schema.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from dataclasses import dataclass

#endregion

#region Login Result

@dataclass(frozen=True)
class LoginResult:
    """
        The outcome of a successful login or refresh.

        Attributes:
            access_token: The signed JWT.
            refresh_token: The plaintext refresh token, shown only this once.
            expires_in: Lifetime of the access token, in seconds.
    """

    access_token: str
    refresh_token: str
    expires_in: int

#endregion