"""API LAYER (INTERNAL)
    Description: Internal HTTP endpoints of the Gateway-Service microservice.
    Responsibility: Handles service-to-service notifications authenticated via a shared internal key.
    Independence: Depends on FastAPI request state for settings, revocation tracking, and WebSocket management, never on other microservices code.
"""

from __future__ import annotations

#region Import

# Standard library
import hmac
import uuid

# Third party
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict

#endregion

#region Router and Schemas

router = APIRouter(prefix="/internal", tags=["internal"])


class RevocationNotice(BaseModel):
    """Payload describing a user revocation event."""

    model_config = ConfigDict(extra="forbid")
    user_id: uuid.UUID

#endregion

#region Revocation Endpoints

@router.post("/revocations", status_code=204)
async def user_revoked(
    body: RevocationNotice,
    request: Request,
    x_internal_key: str | None = Header(default=None),
) -> None:
    """Record the revocation of a user and close their websocket connections.

    Args:
        body: Validated revocation payload containing the target user identifier.
        request: Incoming FastAPI request providing access to application state.
        x_internal_key: Shared internal authentication key from the request header.

    Returns:
        None.

    Raises:
        HTTPException: Raised with status 401 when the internal API key is missing or invalid.
    """
    expected = request.app.state.settings.internal_api_key
    if (
        not expected
        or x_internal_key is None
        or not hmac.compare_digest(x_internal_key.encode(), expected.encode())
    ):
        raise HTTPException(status_code=401, detail="Invalid internal key")

    user_id = str(body.user_id)
    # Record first, so a reconnection attempted right after the close is already refused
    request.app.state.revoked_users.add(user_id)
    await request.app.state.ws_manager.close_user(user_id)

#endregion