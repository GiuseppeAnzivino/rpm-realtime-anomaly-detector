import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api import ws
from config import Settings
from main import create_app

SECRET = "x" * 32


def test_valid_token_then_ping_gets_pong(auth_header):
    token = auth_header()["Authorization"].split()[1]
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"
        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"


def test_wrong_signature_closes_with_1008(auth_header):
    token = auth_header(secret="y" * 32)["Authorization"].split()[1]
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008


def test_first_message_that_is_not_json_closes_with_1008():
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text("ping")
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008


def test_silent_client_is_closed_after_the_timeout(monkeypatch):
    monkeypatch.setattr(ws, "AUTH_TIMEOUT", 0.05)
    client = TestClient(create_app(Settings(cors_origins=[], jwt_secret=SECRET)))
    with client.websocket_connect("/ws") as websocket:
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008


def test_connection_is_tracked_only_after_auth_and_cleaned_up(auth_header):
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


class FakeSocket:
    def __init__(self, fail=False):
        self.closed_with = None
        self._fail = fail

    async def close(self, code):
        if self._fail:
            raise RuntimeError("already closing")
        self.closed_with = code


def test_manager_tracks_several_sockets_of_the_same_user():
    manager = ws.ConnectionManager()

    manager.connect("u1", FakeSocket())
    manager.connect("u1", FakeSocket())

    assert manager.count == 2


def test_manager_disconnect_removes_only_that_socket():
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
    manager = ws.ConnectionManager()

    manager.disconnect(FakeSocket())

    assert manager.count == 0


def test_close_user_closes_only_the_sockets_of_that_user():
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
    assert asyncio.run(ws.ConnectionManager().close_user("nobody")) == 0


def test_close_user_ignores_a_socket_that_is_already_closing():
    manager = ws.ConnectionManager()
    manager.connect("u1", FakeSocket(fail=True))

    assert asyncio.run(manager.close_user("u1")) == 1

def test_close_at_expiry_closes_with_the_token_expired_code():
    socket = FakeSocket()

    asyncio.run(ws._close_at_expiry(socket, time.time() - 1))

    assert socket.closed_with == ws.TOKEN_EXPIRED


def test_close_at_expiry_ignores_a_socket_that_is_already_closing():
    asyncio.run(ws._close_at_expiry(FakeSocket(fail=True), time.time() - 1))


def test_connection_is_closed_when_the_access_token_expires(auth_header):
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
    token = auth_header()["Authorization"].split()[1]
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET))
    app.state.revoked_users.add("someone-else")
    client = TestClient(app)
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": token}))
        assert websocket.receive_text() == "authenticated"