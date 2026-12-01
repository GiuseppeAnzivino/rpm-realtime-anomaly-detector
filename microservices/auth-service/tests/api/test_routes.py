"""
TEST SUITE (AUTHENTICATION API INTEGRATION TESTS)
    Description: Validates the authentication and clinician administration API endpoints through HTTP requests using the FastAPI test client.
    Responsibility: Ensures login produces access and refresh tokens, refresh rotates them, logout revokes them, invalid credentials or tokens return the expected HTTP responses, and malformed requests are rejected; ensures every administration endpoint rejects missing, invalid, expired, wrong-type and non-administrator tokens, and that clinician creation, listing, update, revocation, retention settings and purge behave correctly, report 404/409 errors and never expose password data.
    Independence: Integration tests exercise the real API routes, authentication service, repositories, and database using an isolated in-memory SQLite database without external infrastructure.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.routes import router
from business.security import hash_password
from business.tokens import (
    MIN_SECRET_LENGTH,
    TokenSettings,
    create_access_token,
    decode_access_token,
)
from data.models import Base, User, UserRole
from data.repository import UserRepository



#region Test Configuration
PASSWORD = "correct-password-1"
CLINICIAN_PASSWORD = "clinician-password-1"
NEW_PASSWORD = "another-long-password"
SETTINGS = TokenSettings(jwt_secret="a" * MIN_SECRET_LENGTH)

CLINICIANS_URL = "/api/auth/clinicians"
RETENTION_URL = "/api/auth/settings/retention"
PURGE_URL = "/api/auth/clinicians/purge"
SOME_ID = "00000000-0000-0000-0000-000000000001"

NEW_CLINICIAN_BODY = {
    "email": "new@example.com",
    "full_name": "New Clinician",
    "password": CLINICIAN_PASSWORD,
}

# Every administration endpoint, with a valid body where one is required.
ADMIN_ENDPOINTS = [
    ("GET", CLINICIANS_URL, None),
    ("POST", CLINICIANS_URL, NEW_CLINICIAN_BODY),
    ("PATCH", f"{CLINICIANS_URL}/{SOME_ID}", {"full_name": "Changed"}),
    ("POST", f"{CLINICIANS_URL}/{SOME_ID}/revoke", None),
    ("POST", PURGE_URL, None),
    ("GET", RETENTION_URL, None),
    ("PUT", RETENTION_URL, {"revoked_retention_days": 30}),
]
#endregion


#region Fixtures
@pytest.fixture(name="client")
def fixture_client():
    """Provide a test client backed by the real authentication stack and an in-memory database.

        The database is initialized with one active clinician, one disabled clinician
        and one administrator. The application is configured with a dedicated session
        factory and token settings to keep the test environment isolated from
        production configuration.
    """
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        repository = UserRepository(session)
        repository.add(
            User(
                email="mario@example.com",
                password_hash=hash_password(PASSWORD),
                full_name="Mario",
                role=UserRole.CLINICIAN,
            )
        )
        disabled = repository.add(
            User(
                email="disabled@example.com",
                password_hash=hash_password(PASSWORD),
                full_name="Disabled",
                role=UserRole.CLINICIAN,
            )
        )
        repository.set_active(disabled.user_id, False)
        repository.add(
            User(
                email="admin@example.com",
                password_hash=hash_password(PASSWORD),
                full_name="Admin",
                role=UserRole.ADMIN,
            )
        )

    # Assemble the application with the actual router and test-specific dependencies.
    app = FastAPI()
    app.include_router(router)
    app.state.session_factory = factory
    app.state.token_settings = SETTINGS
    yield TestClient(app)
    engine.dispose()


@pytest.fixture(name="login_body")
def fixture_login_body(client):
    """Log in the active account and provide the JSON body of the response.

        Args:
            client: FastAPI test client used to submit the login request.
    """
    response = client.post(
        "/api/auth/login", json={"email": "mario@example.com", "password": PASSWORD}
    )
    return response.json()


@pytest.fixture(name="bearer")
def fixture_bearer():
    """Provide a factory that builds the Authorization header for an access token."""
    def build(token):
        return {"Authorization": f"Bearer {token}"}
    return build


@pytest.fixture(name="admin_token")
def fixture_admin_token(client):
    """Log in the administrator and provide the access token.

        Args:
            client: FastAPI test client used to submit the login request.
    """
    response = client.post(
        "/api/auth/login", json={"email": "admin@example.com", "password": PASSWORD}
    )
    return response.json()["access_token"]


@pytest.fixture(name="admin_headers")
def fixture_admin_headers(admin_token, bearer):
    """Provide the Authorization header of the administrator.

        Args:
            admin_token: Access token of the administrator.
            bearer: Factory building the Authorization header.
    """
    return bearer(admin_token)


@pytest.fixture(name="clinician_headers")
def fixture_clinician_headers(login_body, bearer):
    """Provide the Authorization header of a clinician, who has no administration rights.

        Args:
            login_body: JSON body returned by a successful clinician login.
            bearer: Factory building the Authorization header.
    """
    return bearer(login_body["access_token"])


@pytest.fixture(name="admin_id")
def fixture_admin_id(admin_token):
    """Provide the identifier of the administrator, read from the access token.

        Args:
            admin_token: Access token of the administrator.
    """
    return decode_access_token(admin_token, SETTINGS)["sub"]


@pytest.fixture(name="created_clinician")
def fixture_created_clinician(client, admin_headers):
    """Create a clinician through the API and provide the JSON body of the response.

        Args:
            client: FastAPI test client used to submit the request.
            admin_headers: Authorization header of the administrator.
    """
    response = client.post(
        CLINICIANS_URL,
        json={
            "email": "rossi@example.com",
            "full_name": "Mario Rossi",
            "password": CLINICIAN_PASSWORD,
        },
        headers=admin_headers,
    )
    return response.json()

#endregion


#region Login Endpoint Tests
def test_login_returns_a_valid_access_token(client):
    """Verify that successful login returns a valid bearer token and expected response fields."""
    response = client.post(
        "/api/auth/login", json={"email": "mario@example.com", "password": PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert decode_access_token(body["access_token"], SETTINGS)["role"] == "clinician"


def test_login_returns_a_refresh_token(login_body):
    """Verify that successful login also returns a non-empty refresh token.

        Args:
            login_body: JSON body returned by a successful login.
    """
    assert login_body["refresh_token"]


def test_login_email_is_case_insensitive(client):
    """Verify that the login endpoint accepts email addresses with different casing."""
    response = client.post(
        "/api/auth/login", json={"email": "MARIO@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    "email, password",
    [
        ("mario@example.com", "wrong-password"),
        ("nobody@example.com", PASSWORD),
        ("disabled@example.com", PASSWORD),
    ],
)
def test_login_with_invalid_credentials_returns_401(client, email, password):
    """Verify that incorrect credentials, unknown accounts, and disabled accounts return HTTP 401.

        Args:
            client: FastAPI test client used to submit login requests.
            email: Email address supplied in the login request.
            password: Password supplied in the login request.
    """
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 401


def test_wrong_password_and_unknown_email_give_the_same_answer(client):
    """Verify that invalid passwords and unknown accounts produce identical responses.

        This prevents the endpoint from revealing whether a given email address
        is associated with a registered account.
    """
    wrong_password = client.post(
        "/api/auth/login", json={"email": "mario@example.com", "password": "wrong-password"}
    )
    unknown_email = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert wrong_password.json() == unknown_email.json()


def test_login_with_invalid_body_returns_422(client):
    """Verify that requests missing required login fields are rejected with HTTP 422."""
    response = client.post("/api/auth/login", json={"email": "mario@example.com"})
    assert response.status_code == 422

#endregion


#region Refresh Endpoint Tests
def test_refresh_returns_a_new_token_pair(client, login_body):
    """Verify that refreshing returns a valid access token and a different refresh token.

        Args:
            client: FastAPI test client used to submit the refresh request.
            login_body: JSON body returned by a successful login.
    """
    response = client.post(
        "/api/auth/refresh", json={"refresh_token": login_body["refresh_token"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["refresh_token"] != login_body["refresh_token"]
    assert decode_access_token(body["access_token"], SETTINGS)["role"] == "clinician"


def test_refresh_with_a_reused_token_returns_401(client, login_body):
    """Verify that a refresh token that was already rotated is rejected with HTTP 401.

        Args:
            client: FastAPI test client used to submit the refresh requests.
            login_body: JSON body returned by a successful login.
    """
    client.post("/api/auth/refresh", json={"refresh_token": login_body["refresh_token"]})

    response = client.post(
        "/api/auth/refresh", json={"refresh_token": login_body["refresh_token"]}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid refresh token"


def test_refresh_with_an_unknown_token_returns_401(client):
    """Verify that a refresh token that was never issued is rejected with HTTP 401."""
    response = client.post("/api/auth/refresh", json={"refresh_token": "unknown"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid refresh token"


def test_refresh_without_a_token_returns_422(client):
    """Verify that a refresh request without a token is rejected with HTTP 422."""
    assert client.post("/api/auth/refresh", json={}).status_code == 422

#endregion


#region Logout Endpoint Tests
def test_logout_returns_204_and_revokes_the_refresh_token(client, login_body):
    """Verify that logout returns HTTP 204 and the revoked token can no longer be refreshed.

        Args:
            client: FastAPI test client used to submit the requests.
            login_body: JSON body returned by a successful login.
    """
    token = login_body["refresh_token"]

    logout = client.post("/api/auth/logout", json={"refresh_token": token})
    refresh = client.post("/api/auth/refresh", json={"refresh_token": token})

    assert logout.status_code == 204
    assert refresh.status_code == 401


def test_logout_twice_returns_204_both_times(client, login_body):
    """Verify that logging out twice with the same token is idempotent.

        Args:
            client: FastAPI test client used to submit the requests.
            login_body: JSON body returned by a successful login.
    """
    token = login_body["refresh_token"]

    first = client.post("/api/auth/logout", json={"refresh_token": token})
    second = client.post("/api/auth/logout", json={"refresh_token": token})

    assert first.status_code == 204
    assert second.status_code == 204


def test_logout_with_an_unknown_token_returns_204(client):
    """Verify that logging out with an unknown token still returns HTTP 204."""
    response = client.post("/api/auth/logout", json={"refresh_token": "unknown"})
    assert response.status_code == 204


def test_logout_without_a_token_returns_422(client):
    """Verify that a logout request without a token is rejected with HTTP 422."""
    assert client.post("/api/auth/logout", json={}).status_code == 422

#endregion


#region Administration Access Control Tests
@pytest.mark.parametrize("method, url, body", ADMIN_ENDPOINTS)
def test_admin_endpoints_without_a_token_return_401(client, method, url, body):
    """Verify that every administration endpoint rejects a request without credentials.

        Args:
            client: FastAPI test client used to submit the request.
            method: HTTP method of the endpoint.
            url: URL of the endpoint.
            body: JSON body of the request, if any.
    """
    response = client.request(method, url, json=body)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("method, url, body", ADMIN_ENDPOINTS)
def test_admin_endpoints_with_a_garbage_token_return_401(client, bearer, method, url, body):
    """Verify that every administration endpoint rejects a token that is not a valid JWT.

        Args:
            client: FastAPI test client used to submit the request.
            bearer: Factory building the Authorization header.
            method: HTTP method of the endpoint.
            url: URL of the endpoint.
            body: JSON body of the request, if any.
    """
    response = client.request(method, url, json=body, headers=bearer("not-a-jwt"))

    assert response.status_code == 401


def test_admin_endpoint_with_a_non_bearer_scheme_returns_401(client):
    """Verify that an Authorization header that is not of the Bearer type is treated as missing."""
    response = client.get(CLINICIANS_URL, headers={"Authorization": "Basic YWRtaW46YWRtaW4="})

    assert response.status_code == 401


def test_admin_endpoint_with_an_expired_token_returns_401(client, bearer):
    """Verify that an administrator token past its expiry time is rejected."""
    token = create_access_token(
        uuid.uuid4(), "admin", SETTINGS, now=datetime.now(timezone.utc) - timedelta(hours=1)
    )

    assert client.get(CLINICIANS_URL, headers=bearer(token)).status_code == 401


def test_admin_endpoint_with_a_token_signed_with_another_key_returns_401(client, bearer):
    """Verify that a token claiming the admin role but signed with another secret is rejected."""
    forged = create_access_token(
        uuid.uuid4(), "admin", TokenSettings(jwt_secret="b" * MIN_SECRET_LENGTH)
    )

    assert client.get(CLINICIANS_URL, headers=bearer(forged)).status_code == 401


def test_admin_endpoint_with_a_token_of_the_wrong_type_returns_401(client, bearer):
    """Verify that a validly signed token that is not an access token is rejected."""
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "admin",
            "type": "refresh",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        SETTINGS.jwt_secret,
        algorithm=SETTINGS.jwt_algorithm,
    )

    assert client.get(CLINICIANS_URL, headers=bearer(token)).status_code == 401


@pytest.mark.parametrize("method, url, body", ADMIN_ENDPOINTS)
def test_admin_endpoints_with_a_clinician_token_return_403(
    client, clinician_headers, method, url, body
):
    """Verify that every administration endpoint rejects a valid token of a clinician.

        Args:
            client: FastAPI test client used to submit the request.
            clinician_headers: Authorization header of a clinician.
            method: HTTP method of the endpoint.
            url: URL of the endpoint.
            body: JSON body of the request, if any.
    """
    response = client.request(method, url, json=body, headers=clinician_headers)

    assert response.status_code == 403


def test_forbidden_create_does_not_create_the_account(client, clinician_headers, admin_headers):
    """Verify that a rejected creation request leaves the database unchanged."""
    client.post(CLINICIANS_URL, json=NEW_CLINICIAN_BODY, headers=clinician_headers)

    emails = [item["email"] for item in client.get(CLINICIANS_URL, headers=admin_headers).json()]
    assert "new@example.com" not in emails

#endregion


#region Clinician Creation Endpoint Tests
def test_create_clinician_returns_201_without_password_data(client, admin_headers):
    """Verify that creation returns the new clinician and never exposes password data."""
    response = client.post(
        CLINICIANS_URL,
        json={**NEW_CLINICIAN_BODY, "email": "  New@Example.COM "},
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@example.com"
    assert body["full_name"] == "New Clinician"
    assert body["role"] == "clinician"
    assert body["is_active"] is True
    assert body["revoked_at"] is None
    assert body["created_at"] is not None
    assert "password" not in response.text


def test_created_clinician_can_login(client, created_clinician):
    """Verify that the password chosen at creation works for login and the role is clinician."""
    response = client.post(
        "/api/auth/login", json={"email": "rossi@example.com", "password": CLINICIAN_PASSWORD}
    )

    assert response.status_code == 200
    assert decode_access_token(response.json()["access_token"], SETTINGS)["role"] == "clinician"


def test_create_clinician_with_a_duplicate_email_returns_409(client, admin_headers):
    """Verify that an already registered email is rejected, ignoring case."""
    response = client.post(
        CLINICIANS_URL,
        json={**NEW_CLINICIAN_BODY, "email": "MARIO@example.com"},
        headers=admin_headers,
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {**NEW_CLINICIAN_BODY, "email": "not-an-email"},
        {**NEW_CLINICIAN_BODY, "password": "short"},
        {"email": "new@example.com", "password": CLINICIAN_PASSWORD},
        {**NEW_CLINICIAN_BODY, "role": "admin"},
    ],
    ids=["bad-email", "short-password", "missing-name", "role-not-allowed"],
)
def test_create_clinician_with_an_invalid_body_returns_422(client, admin_headers, body):
    """Verify that invalid or unexpected fields, including a role, are rejected.

        Args:
            client: FastAPI test client used to submit the request.
            admin_headers: Authorization header of the administrator.
            body: The invalid JSON body.
    """
    response = client.post(CLINICIANS_URL, json=body, headers=admin_headers)

    assert response.status_code == 422

#endregion


#region Clinician Listing Endpoint Tests
def test_list_returns_only_clinicians_ordered_by_name_without_password_data(
    client, admin_headers
):
    """Verify that the list excludes administrators, includes disabled clinicians and is sorted by name."""
    client.post(
        CLINICIANS_URL,
        json={**NEW_CLINICIAN_BODY, "email": "alberti@example.com", "full_name": "Alberti"},
        headers=admin_headers,
    )

    response = client.get(CLINICIANS_URL, headers=admin_headers)

    assert response.status_code == 200
    assert [item["full_name"] for item in response.json()] == ["Alberti", "Disabled", "Mario"]
    assert all(item["role"] == "clinician" for item in response.json())
    assert "password" not in response.text

def test_list_includes_the_creation_time(client, admin_headers):
    """Verify that every listed clinician carries its creation time."""
    response = client.get(CLINICIANS_URL, headers=admin_headers)

    assert response.status_code == 200
    assert all(item["created_at"] for item in response.json())

#endregion


#region Clinician Update Endpoint Tests
def test_update_clinician_changes_the_name(client, admin_headers, created_clinician):
    """Verify that a partial update changes only the given field and exposes no password data."""
    response = client.patch(
        f"{CLINICIANS_URL}/{created_clinician['user_id']}",
        json={"full_name": "Mario R."},
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Mario R."
    assert body["email"] == "rossi@example.com"
    assert "password" not in response.text


def test_update_clinician_changes_the_password(client, admin_headers, created_clinician):
    """Verify that after a password update only the new password works for login."""
    client.patch(
        f"{CLINICIANS_URL}/{created_clinician['user_id']}",
        json={"password": NEW_PASSWORD},
        headers=admin_headers,
    )

    new_login = client.post(
        "/api/auth/login", json={"email": "rossi@example.com", "password": NEW_PASSWORD}
    )
    old_login = client.post(
        "/api/auth/login", json={"email": "rossi@example.com", "password": CLINICIAN_PASSWORD}
    )
    assert new_login.status_code == 200
    assert old_login.status_code == 401


def test_update_clinician_with_an_email_in_use_returns_409(
    client, admin_headers, created_clinician
):
    """Verify that an email already used by another account is rejected."""
    response = client.patch(
        f"{CLINICIANS_URL}/{created_clinician['user_id']}",
        json={"email": "mario@example.com"},
        headers=admin_headers,
    )

    assert response.status_code == 409


def test_update_unknown_clinician_returns_404(client, admin_headers):
    """Verify that updating a nonexistent account returns HTTP 404."""
    response = client.patch(
        f"{CLINICIANS_URL}/{uuid.uuid4()}", json={"full_name": "Nobody"}, headers=admin_headers
    )

    assert response.status_code == 404


def test_update_an_administrator_returns_404(client, admin_headers, admin_id):
    """Verify that an administrator is not reachable through the clinician endpoints."""
    response = client.patch(
        f"{CLINICIANS_URL}/{admin_id}", json={"full_name": "Hacked"}, headers=admin_headers
    )

    assert response.status_code == 404


def test_update_a_revoked_clinician_returns_409(client, admin_headers, created_clinician):
    """Verify that a revoked account can no longer be modified."""
    client.post(f"{CLINICIANS_URL}/{created_clinician['user_id']}/revoke", headers=admin_headers)

    response = client.patch(
        f"{CLINICIANS_URL}/{created_clinician['user_id']}",
        json={"full_name": "Changed"},
        headers=admin_headers,
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"full_name": None},
        {"role": "admin"},
        {"is_active": True},
        {"password": "short"},
        {"email": "not-an-email"},
    ],
    ids=["empty", "null-field", "role", "is-active", "short-password", "bad-email"],
)
def test_update_clinician_with_an_invalid_body_returns_422(
    client, admin_headers, created_clinician, body
):
    """Verify that empty, null, unexpected or invalid fields are rejected.

        Args:
            client: FastAPI test client used to submit the request.
            admin_headers: Authorization header of the administrator.
            created_clinician: The clinician to update.
            body: The invalid JSON body.
    """
    response = client.patch(
        f"{CLINICIANS_URL}/{created_clinician['user_id']}", json=body, headers=admin_headers
    )

    assert response.status_code == 422


def test_update_clinician_with_an_invalid_id_returns_422(client, admin_headers):
    """Verify that an identifier that is not a UUID is rejected."""
    response = client.patch(
        f"{CLINICIANS_URL}/not-a-uuid", json={"full_name": "X"}, headers=admin_headers
    )

    assert response.status_code == 422

#endregion


#region Clinician Revocation Endpoint Tests
def test_revoke_returns_204_and_marks_the_account(client, admin_headers, created_clinician):
    """Verify that revocation disables the account and records the revocation time."""
    response = client.post(
        f"{CLINICIANS_URL}/{created_clinician['user_id']}/revoke", headers=admin_headers
    )

    listed = [
        item
        for item in client.get(CLINICIANS_URL, headers=admin_headers).json()
        if item["email"] == "rossi@example.com"
    ]
    assert response.status_code == 204
    assert listed[0]["is_active"] is False
    assert listed[0]["revoked_at"] is not None


def test_revoke_closes_login_and_refresh(client, admin_headers, created_clinician):
    """Verify that a revoked clinician can neither log in nor refresh an existing session."""
    session_tokens = client.post(
        "/api/auth/login", json={"email": "rossi@example.com", "password": CLINICIAN_PASSWORD}
    ).json()

    client.post(f"{CLINICIANS_URL}/{created_clinician['user_id']}/revoke", headers=admin_headers)

    login = client.post(
        "/api/auth/login", json={"email": "rossi@example.com", "password": CLINICIAN_PASSWORD}
    )
    refresh = client.post(
        "/api/auth/refresh", json={"refresh_token": session_tokens["refresh_token"]}
    )
    assert login.status_code == 401
    assert refresh.status_code == 401


def test_revoke_twice_returns_204_and_keeps_the_first_time(
    client, admin_headers, created_clinician
):
    """Verify that revoking again is idempotent and does not restart the purge period."""
    url = f"{CLINICIANS_URL}/{created_clinician['user_id']}/revoke"
    client.post(url, headers=admin_headers)
    first = [
        item["revoked_at"]
        for item in client.get(CLINICIANS_URL, headers=admin_headers).json()
        if item["email"] == "rossi@example.com"
    ]

    second_response = client.post(url, headers=admin_headers)

    second = [
        item["revoked_at"]
        for item in client.get(CLINICIANS_URL, headers=admin_headers).json()
        if item["email"] == "rossi@example.com"
    ]
    assert second_response.status_code == 204
    assert second == first


def test_revoke_unknown_clinician_returns_404(client, admin_headers):
    """Verify that revoking a nonexistent account returns HTTP 404."""
    response = client.post(f"{CLINICIANS_URL}/{uuid.uuid4()}/revoke", headers=admin_headers)

    assert response.status_code == 404


def test_revoke_an_administrator_returns_404(client, admin_headers, admin_id):
    """Verify that an administrator can never be revoked through the clinician endpoints."""
    response = client.post(f"{CLINICIANS_URL}/{admin_id}/revoke", headers=admin_headers)

    assert response.status_code == 404

def test_revoke_notifies_the_gateway_only_the_first_time(
    client, admin_headers, created_clinician
):
    """Verify that the route announces the revocation once, even if repeated."""
    calls = []
    client.app.state.gateway_notifier = SimpleNamespace(notify_revoked=calls.append)
    url = f"{CLINICIANS_URL}/{created_clinician['user_id']}/revoke"

    client.post(url, headers=admin_headers)
    client.post(url, headers=admin_headers)

    assert calls == [uuid.UUID(created_clinician["user_id"])]


def test_revoke_of_an_unknown_clinician_does_not_notify(client, admin_headers):
    """Verify that nothing is announced when the account does not exist."""
    calls = []
    client.app.state.gateway_notifier = SimpleNamespace(notify_revoked=calls.append)

    client.post(f"{CLINICIANS_URL}/{uuid.uuid4()}/revoke", headers=admin_headers)

    assert calls == []

#endregion


#region Retention Settings Endpoint Tests
def test_retention_is_disabled_by_default(client, admin_headers):
    """Verify that the retention period is null until an administrator sets it."""
    response = client.get(RETENTION_URL, headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {"revoked_retention_days": None}


def test_put_retention_stores_the_value(client, admin_headers):
    """Verify that a new retention period is returned and read back."""
    put = client.put(RETENTION_URL, json={"revoked_retention_days": 30}, headers=admin_headers)
    get = client.get(RETENTION_URL, headers=admin_headers)

    assert put.status_code == 200
    assert put.json() == {"revoked_retention_days": 30}
    assert get.json() == {"revoked_retention_days": 30}


def test_put_retention_with_null_disables_the_purge(client, admin_headers):
    """Verify that null disables the purge after a period had been set."""
    client.put(RETENTION_URL, json={"revoked_retention_days": 30}, headers=admin_headers)

    put = client.put(RETENTION_URL, json={"revoked_retention_days": None}, headers=admin_headers)

    assert put.json() == {"revoked_retention_days": None}
    assert client.get(RETENTION_URL, headers=admin_headers).json() == {
        "revoked_retention_days": None
    }


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"revoked_retention_days": 0},
        {"revoked_retention_days": 3651},
        {"revoked_retention_days": "abc"},
        {"revoked_retention_days": 30, "extra": 1},
    ],
    ids=["missing", "zero", "too-large", "not-a-number", "extra-field"],
)
def test_put_retention_with_an_invalid_body_returns_422(client, admin_headers, body):
    """Verify that missing, out-of-range, non-numeric or unexpected values are rejected.

        Args:
            client: FastAPI test client used to submit the request.
            admin_headers: Authorization header of the administrator.
            body: The invalid JSON body.
    """
    response = client.put(RETENTION_URL, json=body, headers=admin_headers)

    assert response.status_code == 422

#endregion


#region Purge Endpoint Tests
def test_purge_with_retention_disabled_deletes_nothing(client, admin_headers, created_clinician):
    """Verify that the purge does nothing while no retention period is configured."""
    client.post(f"{CLINICIANS_URL}/{created_clinician['user_id']}/revoke", headers=admin_headers)

    response = client.post(PURGE_URL, headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {"deleted": 0}


def test_purge_deletes_only_the_expired_revoked_clinicians(
    client, admin_headers, created_clinician
):
    """Verify that only the clinician revoked longer ago than the retention is deleted.

        The revocation time of the old account is moved back directly in the
        database, because the clock of the service cannot be injected through HTTP.
    """
    recent = client.post(
        CLINICIANS_URL,
        json={**NEW_CLINICIAN_BODY, "email": "bianchi@example.com", "full_name": "Bianchi"},
        headers=admin_headers,
    ).json()
    for account in (created_clinician, recent):
        client.post(f"{CLINICIANS_URL}/{account['user_id']}/revoke", headers=admin_headers)
    with client.app.state.session_factory() as session:
        UserRepository(session).set_revoked(
            uuid.UUID(created_clinician["user_id"]),
            datetime.now(timezone.utc) - timedelta(days=40),
        )
    client.put(RETENTION_URL, json={"revoked_retention_days": 30}, headers=admin_headers)

    response = client.post(PURGE_URL, headers=admin_headers)

    emails = [item["email"] for item in client.get(CLINICIANS_URL, headers=admin_headers).json()]
    assert response.json() == {"deleted": 1}
    assert "rossi@example.com" not in emails
    assert "bianchi@example.com" in emails

#endregion