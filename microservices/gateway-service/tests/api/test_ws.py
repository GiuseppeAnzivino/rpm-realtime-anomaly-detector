import json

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
    assert app.state.ws_manager.count == 0