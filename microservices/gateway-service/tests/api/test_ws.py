from fastapi.testclient import TestClient

from config import Settings
from main import create_app


def test_ping_gets_pong():
    client = TestClient(create_app(Settings(cors_origins=["http://localhost:5173"], jwt_secret="x" * 32)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"


def test_other_messages_get_no_reply():
    client = TestClient(create_app(Settings(cors_origins=["http://localhost:5173"], jwt_secret="x" * 32)))
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text("hello")
        websocket.send_text("ping")
        # The first reply is the pong: "hello" was ignored
        assert websocket.receive_text() == "pong"


def test_connection_is_tracked_and_cleaned_up():
    app = create_app(Settings(cors_origins=["http://localhost:5173"], jwt_secret="x" * 32))
    client = TestClient(app)
    with client.websocket_connect("/ws"):
        assert app.state.ws_manager.count == 1
    assert app.state.ws_manager.count == 0