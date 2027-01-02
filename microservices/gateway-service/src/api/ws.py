"""API LAYER (WEBSOCKET)
    Description: WebSocket channel of the Gateway-Service microservice.
    Responsibility: Authenticates WebSocket clients on the first message, enforces token expiration and revocation, manages active connections, and fans out patient NDJSON streams.
    Independence: Depends on the business layer for token validation and stream fan-out, and on FastAPI application state for connection and revocation tracking, never on other microservices code.
"""

from __future__ import annotations

#region Import

# Standard library
import asyncio
import contextlib
import json
import time
import uuid

# Third party
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

# Business layer
from business.services import IngestionStreamHub, validate_access_token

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

#region Authentication, Expiration, and Stream Helpers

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


async def _forward_patient_stream(
    websocket: WebSocket,
    hub: IngestionStreamHub,
    patient_id: uuid.UUID,
    send_lock: asyncio.Lock,
) -> None:
    """Forward NDJSON payloads for one patient from the hub to the WebSocket.

    Args:
        websocket: Target client WebSocket connection.
        hub: Shared fan-out hub managing the upstream NDJSON stream.
        patient_id: Identifier of the subscribed patient.
        send_lock: Lock protecting concurrent `send_json` calls on the socket.

    Returns:
        None.

    Raises:
        None.
    """
    try:
        async with hub.subscribe(patient_id) as queue:
            while True:
                payload = await queue.get()
                async with send_lock:
                    await websocket.send_json(payload)
    except (asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
        return


async def _cancel_subscriptions(
    subscriptions: dict[uuid.UUID, asyncio.Task[None]],
    patient_id: uuid.UUID | None = None,
) -> None:
    """Cancel one or all active patient stream tasks on the WebSocket.

    Args:
        subscriptions: Mapping of subscribed patient IDs to forward tasks.
        patient_id: Specific patient to unsubscribe, or None to cancel all.

    Returns:
        None.

    Raises:
        None.
    """
    if patient_id is not None:
        task = subscriptions.pop(patient_id, None)
        tasks = [task] if task is not None else []
    else:
        tasks = list(subscriptions.values())
        subscriptions.clear()

    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def _handle_client_message(
    websocket: WebSocket,
    message: str,
    hub: IngestionStreamHub | None,
    subscriptions: dict[uuid.UUID, asyncio.Task[None]],
    send_lock: asyncio.Lock,
) -> None:
    """Process a single incoming client frame after authentication.

    Args:
        websocket: Authenticated client WebSocket connection.
        message: Raw text frame received from the client.
        hub: Optional stream hub from application state.
        subscriptions: Active per-patient forward tasks for this socket.
        send_lock: Lock serializing outbound frames on the socket.

    Returns:
        None.

    Raises:
        None.
    """
    if message == "ping":
        async with send_lock:
            await websocket.send_text("pong")
        return

    try:
        data = json.loads(message)
    except ValueError:
        return

    if not isinstance(data, dict):
        return

    action = data.get("action")
    raw_patient_id = data.get("patient_id")

    if action == "unsubscribe_all":
        await _cancel_subscriptions(subscriptions)
        async with send_lock:
            await websocket.send_json({"type": "unsubscribed_all"})
        return

    if action not in {"subscribe", "unsubscribe"} or not raw_patient_id:
        return

    try:
        patient_id = uuid.UUID(str(raw_patient_id))
    except ValueError:
        async with send_lock:
            await websocket.send_json({"type": "error", "detail": "Invalid patient_id"})
        return

    if action == "unsubscribe":
        await _cancel_subscriptions(subscriptions, patient_id)
        async with send_lock:
            await websocket.send_json(
                {"type": "unsubscribed", "patient_id": str(patient_id)}
            )
        return

    if hub is None:
        async with send_lock:
            await websocket.send_json(
                {"type": "error", "detail": "Ingestion stream unavailable"}
            )
        return

    existing = subscriptions.get(patient_id)
    if existing is None or existing.done():
        subscriptions[patient_id] = asyncio.create_task(
            _forward_patient_stream(websocket, hub, patient_id, send_lock),
            name=f"ws-forward-{patient_id}",
        )

    async with send_lock:
        await websocket.send_json(
            {"type": "subscribed", "patient_id": str(patient_id)}
        )

#endregion

#region WebSocket Endpoint

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Handle WebSocket lifecycle, authentication, token expiry, ping/pong, and streams.

    Args:
        websocket: Incoming client WebSocket connection on `/ws`.

    Returns:
        None.

    Raises:
        None.
    """
    manager = websocket.app.state.ws_manager
    revoked_users = websocket.app.state.revoked_users
    hub: IngestionStreamHub | None = getattr(
        websocket.app.state, "ingestion_stream_hub", None
    )
    expiry_task: asyncio.Task | None = None
    subscriptions: dict[uuid.UUID, asyncio.Task[None]] = {}
    send_lock = asyncio.Lock()

    await websocket.accept()
    try:
        caller = await _authenticate(websocket)
        if caller is None or revoked_users.is_revoked(caller.user_id):
            await websocket.close(code=POLICY_VIOLATION)
            return
        manager.connect(caller.user_id, websocket)
        expiry_task = asyncio.create_task(_close_at_expiry(websocket, caller.exp))
        async with send_lock:
            await websocket.send_text("authenticated")
        while True:
            message = await websocket.receive_text()
            await _handle_client_message(
                websocket,
                message,
                hub,
                subscriptions,
                send_lock,
            )
    except WebSocketDisconnect:
        pass
    finally:
        # Stop active patient stream forwards and expiry timer before disconnecting
        await _cancel_subscriptions(subscriptions)
        if expiry_task is not None:
            expiry_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await expiry_task
        manager.disconnect(websocket)

#endregion