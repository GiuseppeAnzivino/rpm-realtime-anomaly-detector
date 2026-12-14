"""API LAYER (WEBSOCKET)
    Description: WebSocket channel of the Gateway-Service microservice.
    Responsibility: Authenticates WebSocket clients on the first message, enforces token expiration and revocation, and manages active connections.
    Independence: Depends on the business layer for token validation and FastAPI application state for connection and revocation tracking, never on other microservices code.
"""

from __future__ import annotations

#region Import

# Standard library
import asyncio
import json
import time

# Third party
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

# Business layer
from business.services import validate_access_token

# Application exceptions
from exceptions import InvalidTokenError

#endregion

#region Router and Close Constants

router = APIRouter()

POLICY_VIOLATION = 1008
# Seconds the client has to send its token after connecting
AUTH_TIMEOUT = 5.0

# Close code sent when the access token the connection was opened with expires
TOKEN_EXPIRED = 4401

#endregion

#region Connection Management

class ConnectionManager:
    """Tracks the authenticated connections of each user."""

    #region Lifecycle and Membership

    def __init__(self):
        """Initialize empty user-to-socket and socket-to-user mappings."""
        self._by_user: dict[str, set[WebSocket]] = {}
        self._owner: dict[WebSocket, str] = {}

    def connect(self, user_id: str, websocket: WebSocket):
        """Register a newly authenticated WebSocket connection for a user.

        Args:
            user_id: Identifier of the authenticated user.
            websocket: Active WebSocket connection to associate with the user.

        Returns:
            None.

        Raises:
            None.
        """
        self._by_user.setdefault(user_id, set()).add(websocket)
        self._owner[websocket] = user_id

    def disconnect(self, websocket: WebSocket):
        """Unregister a WebSocket connection and clean up empty user entries.

        Args:
            websocket: WebSocket connection being disconnected.

        Returns:
            None.

        Raises:
            None.
        """
        user_id = self._owner.pop(websocket, None)
        if user_id is None:
            return  # never authenticated
        sockets = self._by_user.get(user_id)
        if sockets is not None:
            sockets.discard(websocket)
            if not sockets:
                del self._by_user[user_id]

    #endregion

    #region Teardown and Inspection

    async def close_user(self, user_id: str, code: int = POLICY_VIOLATION) -> int:
        """Close every connection of a user and return how many were closed.

        Args:
            user_id: Identifier of the user whose connections are closed.
            code: WebSocket close status code sent to each connection.

        Returns:
            The number of connections targeted for closing.

        Raises:
            None.
        """
        sockets = list(self._by_user.get(user_id, ()))
        for websocket in sockets:
            try:
                await websocket.close(code=code)
            except RuntimeError:
                pass  # already closing
        return len(sockets)

    @property
    def count(self) -> int:
        """Return the total number of tracked active connections.

        Args:
            None.

        Returns:
            Total count of registered WebSocket connections.

        Raises:
            None.
        """
        return len(self._owner)

    #endregion

#endregion

#region Authentication and Expiration Helpers

async def _authenticate(websocket: WebSocket):
    """Read the first message and return the caller, or None if it is not valid.

    Args:
        websocket: Accepted WebSocket connection awaiting the initial auth payload.

    Returns:
        Validated caller object from token verification, or None if authentication fails.

    Raises:
        None.
    """
    settings = websocket.app.state.settings
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=AUTH_TIMEOUT)
        token = json.loads(raw)["token"]
        return validate_access_token(token, settings.jwt_secret, settings.jwt_algorithm)
    except (asyncio.TimeoutError, ValueError, KeyError, TypeError, InvalidTokenError):
        return None


async def _close_at_expiry(websocket: WebSocket, exp: float) -> None:
    """Close the connection when the access token it was opened with expires.

    Args:
        websocket: Authenticated WebSocket connection to close at expiration.
        exp: Token expiration timestamp in seconds since the epoch.

    Returns:
        None.

    Raises:
        None.
    """
    await asyncio.sleep(max(0.0, exp - time.time()))
    try:
        await websocket.close(code=TOKEN_EXPIRED)
    except RuntimeError:
        pass  # already closed

#endregion

#region WebSocket Endpoint

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Handle WebSocket lifecycle, authentication, token expiry, and ping/pong frames.

    Args:
        websocket: Incoming client WebSocket connection on `/ws`.

    Returns:
        None.

    Raises:
        None.
    """
    manager = websocket.app.state.ws_manager
    revoked_users = websocket.app.state.revoked_users
    expiry_task: asyncio.Task | None = None
    await websocket.accept()
    try:
        caller = await _authenticate(websocket)
        if caller is None or revoked_users.is_revoked(caller.user_id):
            await websocket.close(code=POLICY_VIOLATION)
            return
        manager.connect(caller.user_id, websocket)
        expiry_task = asyncio.create_task(_close_at_expiry(websocket, caller.exp))
        await websocket.send_text("authenticated")
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        # Cancel background expiration timer before cleanup so it cannot fire after exit
        if expiry_task is not None:
            expiry_task.cancel()
        manager.disconnect(websocket)

#endregion