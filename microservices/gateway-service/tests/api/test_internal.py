import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from config import Settings
from main import create_app

SECRET = "x" * 32
KEY = "k" * 32
URL = "/internal/revocations"
GOOD = {"X-Internal-Key": KEY}
BAD = {"X-Internal-Key": "w" * 32}


@pytest.fixture(name="app")
def fixture_app():
    return create_app(Settings(cors_origins=[], jwt_secret=SECRET, internal_api_key=KEY))


@pytest.fixture(name="client")
def fixture_client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture(name="make_token")
def fixture_make_token():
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
    def make(user_id):
        return {"user_id": str(user_id)}

    return make


def test_without_the_key_returns_401(client, notice):
    assert client.post(URL, json=notice(uuid.uuid4())).status_code == 401


def test_with_a_wrong_key_returns_401(client, notice):
    assert client.post(URL, json=notice(uuid.uuid4()), headers=BAD).status_code == 401


def test_a_jwt_does_not_replace_the_internal_key(client, notice, auth_header):
    response = client.post(URL, json=notice(uuid.uuid4()), headers=auth_header())

    assert response.status_code == 401


def test_an_empty_configured_key_rejects_everything(notice):
    app = create_app(Settings(cors_origins=[], jwt_secret=SECRET, internal_api_key=""))
    with TestClient(app) as client:
        response = client.post(URL, json=notice(uuid.uuid4()), headers={"X-Internal-Key": ""})

    assert response.status_code == 401


@pytest.mark.parametrize(
    "body",
    [{}, {"user_id": "not-a-uuid"}, {"user_id": str(uuid.uuid4()), "extra": 1}],
    ids=["missing", "not-a-uuid", "extra-field"],
)
def test_invalid_body_returns_422(client, body):
    assert client.post(URL, json=body, headers=GOOD).status_code == 422


def test_valid_notice_for_an_unknown_user_returns_204(client, notice):
    assert client.post(URL, json=notice(uuid.uuid4()), headers=GOOD).status_code == 204


def test_valid_notice_closes_the_websocket_of_that_user(client, app, notice, make_token):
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
    user_id = uuid.uuid4()
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": make_token(user_id)}))
        assert websocket.receive_text() == "authenticated"

        client.post(URL, json=notice(user_id), headers=BAD)

        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"


def test_notice_for_another_user_leaves_the_connection_open(client, notice, make_token):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text(json.dumps({"type": "auth", "token": make_token(uuid.uuid4())}))
        assert websocket.receive_text() == "authenticated"

        client.post(URL, json=notice(uuid.uuid4()), headers=GOOD)

        websocket.send_text("ping")
        assert websocket.receive_text() == "pong"

def test_valid_notice_records_the_revocation(client, app, notice):
    user_id = uuid.uuid4()

    client.post(URL, json=notice(user_id), headers=GOOD)

    assert app.state.revoked_users.is_revoked(str(user_id))


def test_wrong_key_does_not_record_the_revocation(client, app, notice):
    user_id = uuid.uuid4()

    client.post(URL, json=notice(user_id), headers=BAD)

    assert not app.state.revoked_users.is_revoked(str(user_id))


def test_notice_for_another_user_does_not_revoke_this_one(client, app, notice):
    revoked_id = uuid.uuid4()
    other_id = uuid.uuid4()

    client.post(URL, json=notice(revoked_id), headers=GOOD)

    assert not app.state.revoked_users.is_revoked(str(other_id))