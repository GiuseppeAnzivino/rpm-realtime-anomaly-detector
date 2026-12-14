"""BUSINESS LAYER (AUTHENTICATION)
    Description: Access token verification and caller identity extraction for the Gateway-Service microservice.
    Responsibility: Validates JWT signatures, expiration, token type, and role claims to produce an immutable Caller identity.
    Independence: Depends only on standard library utilities and PyJWT, never on transport layers or other microservices code.
"""

from __future__ import annotations

#region Import

# Standard library
from dataclasses import dataclass

# Third party
import jwt

#endregion

#region Token and Role Constants

ACCESS_TOKEN_TYPE = "access"

# Role values inside the token (auth-service enum) -> role names used by the gateway
ROLE_ADMIN = "ROLE_ADMIN"
ROLE_CLINICIAN = "ROLE_CLINICIAN"
ROLES_BY_CLAIM = {
    "admin": ROLE_ADMIN,
    "clinician": ROLE_CLINICIAN,
}

#endregion

#region Exceptions and Models

class InvalidTokenError(Exception):
    """The token is missing, malformed, expired, forged or of the wrong type."""


@dataclass(frozen=True)
class Caller:
    """Authenticated caller identity extracted from a validated access token."""

    user_id: str
    role: str
    exp: float

#endregion

#region Token Validation

def validate_access_token(token: str, secret: str, algorithm: str = "HS256") -> Caller:
    """Verify signature, expiry and type of an access token and return the caller.

    Args:
        token: Encoded JWT access token string.
        secret: Signing key or secret used to verify the token signature.
        algorithm: JWT signing algorithm expected by the verifier.

    Returns:
        Frozen Caller instance containing the subject user identifier, mapped role, and expiration timestamp.

    Raises:
        InvalidTokenError: Raised when decoding fails, required claims are missing, the token type
            mismatches ACCESS_TOKEN_TYPE, or the role claim is not recognized.
    """
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as error:
        raise InvalidTokenError(str(error)) from error

    # Check token type after signature/claim verification so forged or expired tokens fail first
    if claims.get("type") != ACCESS_TOKEN_TYPE:
        raise InvalidTokenError("Wrong token type")

    role = ROLES_BY_CLAIM.get(claims.get("role"))
    if role is None:
        raise InvalidTokenError("Unknown role")

    return Caller(
        user_id=str(claims["sub"]),
        role=role,
        exp=float(claims["exp"]),
    )

#endregion