"""Internal endpoints, called by other services and authenticated with a shared key."""
import hmac
import uuid

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict

router = APIRouter(prefix="/internal", tags=["internal"])


class RevocationNotice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: uuid.UUID


@router.post("/revocations", status_code=204)
async def user_revoked(
    body: RevocationNotice,
    request: Request,
    x_internal_key: str | None = Header(default=None),
) -> None:
    """Record the revocation of a user and close their websocket connections."""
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