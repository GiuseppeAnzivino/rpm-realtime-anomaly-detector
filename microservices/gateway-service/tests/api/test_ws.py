"""TESTS (WEBSOCKET AND CONNECTION MANAGER)
    Description: Test suite for the WebSocket channel, first-message authentication, token expiry, revocation checks, stream subscriptions, and ConnectionManager.
    Responsibility: Verifies WebSocket handshake authentication, timeouts, ping/pong messages, subscribe/unsubscribe NDJSON forwarding, connection tracking, and close status codes.
    Independence: Exercises the WebSocket endpoint, stream helpers, and ConnectionManager using TestClient, monkeypatch, asyncio.run, and FakeSocket without modifying production code.
"""

from __future__ import annotations

# region Import

# Standard library
import asyncio
import contextlib
import json
import time
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

# Third party
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

# API layer
from api import ws

# Configuration layer
from config import Settings

# Main layer
from main import create_app

# endregion

# region Test Constants

SECRET = "x" * 32

# endregion

# region Test Doubles


class FakeSocket:
    """Minimal WebSocket test double recording close codes or simulating close errors."""

    # region Lifecycle and Close Simulation

    def __init__(self, fail=False):
        """Initialize the fake socket with optional close failure simulation."""
        self.closed_with = None
        self._fail = fail

    async def close(self, code):
        """Record the close code or raise `RuntimeError` when configured to fail."""
        if self._fail:
            raise RuntimeError("already closing")
        self.closed_with = code

    # endregion


def fixture_hub_stub(events_by_patient: dict[uuid.UUID, list[dict[str, object]]] | None = None):
    """Build a lightweight IngestionStreamHub stub with async context manager subscribe."""
    events_map = events_by_patient or {}
    subscriptions_opened: list[uuid.UUID] = []
    subscriptions_closed: list[uuid.UUID] = []
    hold_events: dict[uuid.UUID, asyncio.Event] = {}

    class _HubProxy:
        def __init__(self):
            self.closed = False

        @contextlib.asynccontextmanager
        async def subscribe(self, patient_id: uuid.UUID):
            subscriptions_opened.append(patient_id)
            queue: asyncio.Queue[dict[str, object]] = asyncio.Queue()
            for payload in events_map.get(patient_id, []):
                queue.put_nowait(payload)
            gate = hold_events.setdefault(patient_id, asyncio.Event())
            try:
                yield queue
                await gate.wait()
            finally:
                subscriptions_closed.append(patient_id)

        async def close(self):
            self.closed = True
            for gate in hold_events.values():
                gate.set()

    hub = _HubProxy()
    return SimpleNamespace(
        hub=hub,
        opened=subscriptions_opened,
        closed=subscriptions_closed,
        gates=hold_events,
    )


def fixture_ws_stub(messages: list[str] | None = None):
    """Build a minimal WebSocket stub for direct async helper tests."""
    sent_text: list[str] = []
    sent_json: list[dict[str, object]] = []
    incoming = list(messages or [])

    async def fixture_send_text(value: str):
        sent_text.append(value)

    async def fixture_send_json(payload: dict[str, object]):
        sent_json.append(payload)

    async def fixture_receive_text() -> str:
        if incoming:
            return incoming.pop(0)
        await asyncio.sleep(60)
        return ""

    return SimpleNamespace(
        send_text=AsyncMock(side_effect=fixture_send_text),
        send_json=AsyncMock(side_effect=fixture_send_json),
        receive_text=AsyncMock(side_effect=fixture_receive_text),
        sent_text=sent_text,
        sent_json=sent_json,
    )


# endregion

# region WebSocket Endpoint Tests


def test_valid_token_then_ping_gets_pong(auth_header):
    """Ensure a valid bearer token authenticates the WebSocket and ping replies with pong."""
    token = auth_header()["Authorization"].split()[1]
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"
        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"


def test_wrong_signature_closes_with_1008(auth_header):
    """Ensure a token signed with an invalid secret closes the socket with code 1008."""
    token = auth_header(secret="y" * 32)["Authorization"].split()[1]
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008


def test_first_message_that_is_not_json_closes_with_1008():
    """Ensure a non-JSON initial message fails authentication and closes with code 1008."""
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text("ping")
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008


def test_silent_client_is_closed_after_the_timeout(monkeypatch):
    """Ensure a client that sends no auth message before timeout is closed with 1008."""
    monkeypatch.setattr(ws, "AUTH_TIMEOUT", 0.05)
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008


def test_connection_is_tracked_only_after_auth_and_cleaned_up(auth_header):
    """Ensure connections register after authentication and are removed on disconnect."""
    token = auth_header()["Authorization"].split()[1]
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        assert app.state.ws_manager.count == 0
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"
        assert app.state.ws_manager.count == 1
        assert "42" in app.state.ws_manager._by_user  # sub of auth_header()
    assert app.state.ws_manager.count == 0
    assert "42" not in app.state.ws_manager._by_user


# endregion

# region Stream Subscription Tests


def test_subscribe_without_hub_returns_error_message(auth_header):
    """Ensure subscribing when ingestion_stream_hub is None returns an error frame."""
    token = auth_header()["Authorization"].split()[1]
    patient_id = str(uuid.uuid4())
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"
        websocket.send_text(json.dumps({"action": "subscribe", "patient_id": patient_id}))
        assert websocket.receive_json() == {
            "type": "error",
            "detail": "Ingestion stream unavailable",
        }


def test_subscribe_invalid_patient_id_returns_error_message(auth_header):
    """Ensure a malformed patient_id returns an error frame without creating tasks."""
    token = auth_header()["Authorization"].split()[1]
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"
        websocket.send_text(json.dumps({"action": "subscribe", "patient_id": "not-a-uuid"}))
        assert websocket.receive_json() == {
            "type": "error",
            "detail": "Invalid patient_id",
        }


def test_subscribe_forwards_payloads_and_unsubscribe_all_cleans_up(auth_header):
    """Ensure subscribe forwards hub payloads and unsubscribe_all cancels active streams."""
    token = auth_header()["Authorization"].split()[1]
    patient_id = uuid.uuid4()
    payload = {"type": "window", "patient_id": str(patient_id), "window": {"seq": 1}}
    stub = fixture_hub_stub({patient_id: [payload]})

    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    app.state.ingestion_stream_hub = stub.hub
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"

        websocket.send_text(json.dumps({"action": "subscribe", "patient_id": str(patient_id)}))
        received = [websocket.receive_json() for _ in range(2)]
        assert {"type": "subscribed", "patient_id": str(patient_id)} in received
        assert payload in received

        websocket.send_text(json.dumps({"action": "unsubscribe_all"}))
        assert websocket.receive_json() == {"type": "unsubscribed_all"}

    assert patient_id in stub.opened


def test_handle_client_message_unsubscribe_cancels_single_subscription():
    """Ensure unsubscribe cancels only the requested patient task and acknowledges."""
    patient_a = uuid.uuid4()
    patient_b = uuid.uuid4()
    stub = fixture_hub_stub()
    socket = fixture_ws_stub()

    async def fixture_run():
        send_lock = asyncio.Lock()
        subscriptions: dict[uuid.UUID, asyncio.Task[None]] = {}

        await ws._handle_client_message(
            socket,
            json.dumps({"action": "subscribe", "patient_id": str(patient_a)}),
            stub.hub,
            subscriptions,
            send_lock,
        )
        await ws._handle_client_message(
            socket,
            json.dumps({"action": "subscribe", "patient_id": str(patient_b)}),
            stub.hub,
            subscriptions,
            send_lock,
        )
        await asyncio.sleep(0)

        await ws._handle_client_message(
            socket,
            json.dumps({"action": "unsubscribe", "patient_id": str(patient_a)}),
            stub.hub,
            subscriptions,
            send_lock,
        )

        assert patient_a not in subscriptions
        assert patient_b in subscriptions
        assert {"type": "unsubscribed", "patient_id": str(patient_a)} in socket.sent_json

        await ws._cancel_subscriptions(subscriptions)
        await stub.hub.close()

    asyncio.run(fixture_run())


# endregion

# region ConnectionManager Tests


def test_manager_tracks_several_sockets_of_the_same_user():
    """Ensure ConnectionManager counts multiple sockets belonging to one user."""
    manager = ws.ConnectionManager()

    manager.connect("u1", FakeSocket())
    manager.connect("u1", FakeSocket())

    assert manager.count == 2


def test_manager_disconnect_removes_only_that_socket():
    """Ensure disconnecting one socket leaves other sockets of the same user active."""
    manager = ws.ConnectionManager()
    first, second = FakeSocket(), FakeSocket()
    manager.connect("u1", first)
    manager.connect("u1", second)

    manager.disconnect(first)
    assert manager.count == 1

    manager.disconnect(second)
    assert manager.count == 0
    assert "u1" not in manager._by_user


def test_manager_disconnect_of_an_unknown_socket_does_nothing():
    """Ensure disconnecting an unregistered socket is a no-op."""
    manager = ws.ConnectionManager()

    manager.disconnect(FakeSocket())

    assert manager.count == 0


def test_close_user_closes_only_the_sockets_of_that_user():
    """Ensure `close_user` closes target user sockets while leaving other users open."""
    manager = ws.ConnectionManager()
    mine_a, mine_b, other = FakeSocket(), FakeSocket(), FakeSocket()
    manager.connect("u1", mine_a)
    manager.connect("u1", mine_b)
    manager.connect("u2", other)

    closed = asyncio.run(manager.close_user("u1"))

    assert closed == 2
    assert mine_a.closed_with == ws.POLICY_VIOLATION
    assert mine_b.closed_with == ws.POLICY_VIOLATION
    assert other.closed_with is None


def test_close_user_of_an_unknown_user_returns_zero():
    """Ensure closing connections for a user with no active sockets returns 0."""
    assert asyncio.run(ws.ConnectionManager().close_user("nobody")) == 0


def test_close_user_ignores_a_socket_that_is_already_closing():
    """Ensure `close_user` suppresses `RuntimeError` when a socket is already closing."""
    manager = ws.ConnectionManager()
    manager.connect("u1", FakeSocket(fail=True))

    assert asyncio.run(manager.close_user("u1")) == 1


# endregion

# region Token Expiration and Revocation Tests


def test_close_at_expiry_closes_with_the_token_expired_code():
    """Ensure `_close_at_expiry` closes an expired socket with `TOKEN_EXPIRED`."""
    socket = FakeSocket()

    asyncio.run(ws._close_at_expiry(socket, time.time() - 1))

    assert socket.closed_with == ws.TOKEN_EXPIRED


def test_close_at_expiry_ignores_a_socket_that_is_already_closing():
    """Ensure `_close_at_expiry` ignores `RuntimeError` if closing fails mid-tear-down."""
    asyncio.run(ws._close_at_expiry(FakeSocket(fail=True), time.time() - 1))


def test_connection_is_closed_when_the_access_token_expires(auth_header):
    """Ensure an open WebSocket is closed with `TOKEN_EXPIRED` when its token expires."""
    # exp is stored in whole seconds, so leave a few seconds of margin
    token = auth_header(minutes=3 / 60)["Authorization"].split()[1]
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == ws.TOKEN_EXPIRED


def test_revoked_user_cannot_open_a_connection(auth_header):
    """Ensure a revoked user is rejected with code 1008 after authentication."""
    token = auth_header()["Authorization"].split()[1]
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    app.state.revoked_users.add("42")
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008
    assert app.state.ws_manager.count == 0


def test_other_users_can_still_connect_when_someone_is_revoked(auth_header):
    """Ensure revoking another user does not block a non-revoked user from connecting."""
    token = auth_header()["Authorization"].split()[1]
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    app.state.revoked_users.add("someone-else")
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"


# endregion
