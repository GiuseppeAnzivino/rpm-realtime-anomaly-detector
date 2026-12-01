"""WebSocket channel, authenticated with a first message. Live telemetry comes with 2.02 / 2.03."""
import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from business.auth import InvalidTokenError, validate_access_token

router = APIRouter()

POLICY_VIOLATION = 1008
# Seconds the client has to send its token after connecting
AUTH_TIMEOUT = 5.0


class ConnectionManager:
    """Tracks the authenticated connections of each user."""

    def __init__(self):
        self._by_user: dict[str, set[WebSocket]] = {}
        self._owner: dict[WebSocket, str] = {}

    def connect(self, user_id: str, websocket: WebSocket):
        self._by_user.setdefault(user_id, set()).add(websocket)
        self._owner[websocket] = user_id

    def disconnect(self, websocket: WebSocket):
        user_id = self._owner.pop(websocket, None)
        if user_id is None:
            return  # never authenticated
        sockets = self._by_user.get(user_id)
        if sockets is not None:
            sockets.discard(websocket)
            if not sockets:
                del self._by_user[user_id]

    async def close_user(self, user_id: str, code: int = POLICY_VIOLATION) -> int:
        """Close every connection of a user and return how many were closed."""
        sockets = list(self._by_user.get(user_id, ()))
        for websocket in sockets:
            try:
                await websocket.close(code=code)
            except RuntimeError:
                pass  # already closing
        return len(sockets)

    @property
    def count(self) -> int:
        return len(self._owner)


async def _authenticate(websocket: WebSocket):
    """Read the first message and return the caller, or None if it is not valid."""
    settings = websocket.app.state.settings
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=AUTH_TIMEOUT)
        token = json.loads(raw)["token"]
        return validate_access_token(token, settings.jwt_secret, settings.jwt_algorithm)
    except (asyncio.TimeoutError, ValueError, KeyError, TypeError, InvalidTokenError):
        return None


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    manager = websocket.app.state.ws_manager
    await websocket.accept()
    try:
        caller = await _authenticate(websocket)
        if caller is None:
            await websocket.close(code=POLICY_VIOLATION)
            return
        manager.connect(caller.user_id, websocket)
        await websocket.send_text("authenticated")
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)