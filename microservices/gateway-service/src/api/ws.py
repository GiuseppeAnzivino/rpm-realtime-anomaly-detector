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
    def __init__(self):
        self.active: set[WebSocket] = set()

    def connect(self, websocket: WebSocket):
        self.active.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active.discard(websocket)

    @property
    def count(self) -> int:
        return len(self.active)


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
        manager.connect(websocket)
        await websocket.send_text("authenticated")
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)