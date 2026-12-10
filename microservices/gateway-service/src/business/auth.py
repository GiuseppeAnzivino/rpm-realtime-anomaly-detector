"""Access token validation: who is calling and with which role."""
from dataclasses import dataclass

import jwt

ACCESS_TOKEN_TYPE = "access"

# Role values inside the token (auth-service enum) -> role names used by the gateway
ROLE_ADMIN = "ROLE_ADMIN"
ROLE_CLINICIAN = "ROLE_CLINICIAN"
ROLES_BY_CLAIM = {
    "admin": ROLE_ADMIN,
    "clinician": ROLE_CLINICIAN,
}


class InvalidTokenError(Exception):
    """The token is missing, malformed, expired, forged or of the wrong type."""


@dataclass(frozen=True)
class Caller:
    user_id: str
    role: str
    exp: float


def validate_access_token(token: str, secret: str, algorithm: str = "HS256") -> Caller:
    """Verify signature, expiry and type of an access token and return the caller."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as error:
        raise InvalidTokenError(str(error)) from error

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