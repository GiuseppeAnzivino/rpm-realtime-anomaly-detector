"""TESTS (INTERNAL REVOCATIONS)
    Description: Integration and unit test suite for internal revocation notifications and WebSocket closure in Gateway-Service.
    Responsibility: Verifies internal API key authentication, payload validation, revocation recording, and WebSocket disconnection behavior.
    Independence: Exercises the Gateway-Service application factory and FastAPI test client against test fixtures without modifying production source code.
"""

from __future__ import annotations

#region Import

# Standard library
import json
import uuid
from datetime import datetime, timedelta, timezone

# Third party
import jwt
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

# Configuration layer
from config import Settings

# Main layer
from main import create_app

#endregion

#region Test Constants

SECRET = "x" * 32
KEY = "k" * 32
URL = "/internal/revocations"
GOOD = {"X-Internal-Key": KEY}
BAD = {"X-Internal-Key": "w" * 32}

#endregion

#region Fixtures

@pytest.fixture(name="app")
def fixture_app():
    """Create a Gateway-Service app configured with a test secret and internal key."""
    return create_app(Settings(cors_origins=[], jwt_secret=SECRET, internal_api_key=KEY))


@pytest.fixture(name="client")
def fixture_client(app):
    """Provide a FastAPI TestClient bound to the test application lifecycle."""
    with TestClient(app) as client:
        yield client


@pytest.fixture(name="make_token")
def fixture_make_token():
    """Provide a factory that builds signed access JWTs for a given user ID."""
    def make(user_id):
        now = datetime.now(timezone.utc)
        claims = {
            "sub": str(user_id),
            "role": "clinician",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=15),
        }
        return jwt.encode(claims, SECRET, algorithm="HS256")

    return make


@pytest.fixture(name="notice")
def fixture_notice():
    """Provide a factory that builds a revocation payload dictionary for a user ID."""
    def make(user_id):
        return {"user_id": str(user_id)}

    return make

#endregion

#region Authentication Tests

def test_without_the_key_returns_401(client, notice):
    """Ensure requests omitting the internal key header are rejected with 401."""
    assert client.post(URL, json=notice(uuid.uuid4())).status_code == 401


def test_with_a_wrong_key_returns_401(client, notice):
    """Ensure requests with an incorrect internal key are rejected with 401."""
    assert client.post(URL, json=notice(uuid.uuid4()), headers=BAD).status_code == 401


def test_a_jwt_does_not_replace_the_internal_key(client, notice, auth_header):
    """Ensure a valid bearer JWT cannot authenticate calls to the internal endpoint."""
    response = client.post(URL, json=notice(uuid.uuid4()), headers=auth_header())

    assert response.status_code == 401


def test_an_empty_configured_key_rejects_everything(notice):
    """Ensure an empty configured internal API key rejects requests even when empty header is sent."""
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET, internal_api_key=""))
    with TestClient(app) as client:
        response = client.post(URL, json=notice(uuid.uuid4()), headers={"X-Internal-Key": ""})

    assert response.status_code == 401

#endregion

#region Payload Validation and WebSocket Closure Tests

@pytest.mark.parametrize(
    "body",
    [{}, {"user_id": "not-a-uuid"}, {"user_id": str(uuid.uuid4()), "extra": 1}],
    ids=["missing", "not-a-uuid", "extra-field"],
)
def test_invalid_body_returns_422(client, body):
    """Ensure malformed, incomplete, or unexpected-field payloads return 422."""
    assert client.post(URL, json=body, headers=GOOD).status_code == 422

def test_valid_notice_for_an_unknown_user_returns_204(client, notice):
    """Ensure a valid revocation notice for an unconnected or unknown user returns 204."""
    assert client.post(URL, json=notice(uuid.uuid4()), headers=GOOD).status_code == 204


def test_valid_notice_closes_the_websocket_of_that_user(client, app, notice, make_token):
    """Ensure a valid revocation closes active WebSocket connections with code 1008."""
    user_id = uuid.uuid4()
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": make_token(user_id)}))
        assert websocket.receive_text() == "authenticated"

        response = client.post(URL, json=notice(user_id), headers=GOOD)

        assert response.status_code == 204
        with pytest.raises(WebSocketDisconnect) as closed:
            websocket.receive_text()
    assert closed.value.code == 1008
    assert app.state.ws_manager.count == 0


def test_wrong_key_does_not_close_the_connection(client, notice, make_token):
    """Ensure an unauthorized revocation attempt leaves an authenticated WebSocket open."""
    user_id = uuid.uuid4()
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": make_token(user_id)}))
        assert websocket.receive_text() == "authenticated"

        client.post(URL, json=notice(user_id), headers=BAD)

        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"


def test_notice_for_another_user_leaves_the_connection_open(client, notice, make_token):
    """Ensure revoking a different user does not close the active WebSocket of another user."""
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": make_token(uuid.uuid4())}))
        assert websocket.receive_text() == "authenticated"

        client.post(URL, json=notice(uuid.uuid4()), headers=GOOD)

        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"

#endregion

#region Revocation State Tests

def test_valid_notice_records_the_revocation(client, app, notice):
    """Ensure a valid revocation request marks the user ID as revoked in app state."""
    user_id = uuid.uuid4()

    client.post(URL, json=notice(user_id), headers=GOOD)

    assert app.state.revoked_users.is_revoked(str(user_id))


def test_wrong_key_does_not_record_the_revocation(client, app, notice):
    """Ensure an invalid internal key does not record a revocation for the target user."""
    user_id = uuid.uuid4()

    client.post(URL, json=notice(user_id), headers=BAD)

    assert not app.state.revoked_users.is_revoked(str(user_id))


def test_notice_for_another_user_does_not_revoke_this_one(client, app, notice):
    """Ensure revoking one user does not mark a different user ID as revoked."""
    revoked_id = uuid.uuid4()
    other_id = uuid.uuid4()

    client.post(URL, json=notice(revoked_id), headers=GOOD)

    assert not app.state.revoked_users.is_revoked(str(other_id))

#endregion