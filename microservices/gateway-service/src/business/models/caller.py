"""BUSINESS LAYER (CALLER MODEL)
    Description: Identity of the caller of the Gateway-Service.
    Responsibility: Describes the authenticated caller extracted from a validated access token, as an immutable value object.
    Independence: Plain dataclass, no dependency on other layers.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from dataclasses import dataclass

#endregion

#region Caller

@dataclass(frozen=True)
class Caller:
    """Authenticated caller identity extracted from a validated access token.

    Attributes:
        user_id: Identifier of the user.
        role: Role of the user, as carried by the token.
        exp: Expiry of the access token, as a Unix timestamp in seconds.
    """

    user_id: str
    role: str
    exp: float

#endregion