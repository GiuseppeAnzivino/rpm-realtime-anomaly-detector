"""PRESENTATION LAYER (TOKEN RESPONSE SCHEMAS)
    Description: Response models for authentication token issuance and renewal.
    Responsibility: Defines the structure of the tokens returned after successful login or token refresh.
    Independence: Depends only on Pydantic.
"""

from __future__ import annotations # Defer type annotation evaluation

from pydantic import BaseModel

#region Response Models

class TokenResponse(BaseModel):
    """The tokens returned by a successful login or refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

#endregion