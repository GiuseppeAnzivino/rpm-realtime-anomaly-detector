"""TEST MODULE (API DEPENDENCIES INTEGRATION TESTS)
    Description: Validates authentication and authorization dependencies through the administration API endpoints.
    Responsibility: Ensures that administration endpoints reject missing, invalid, expired, wrong-type and non-administrator tokens.
    Independence: Uses the shared API test client and its isolated SQLite database.
"""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from business.security import (
    TokenSettings,
    create_access_token,
)

MIN_SECRET_LENGTH = 32

#region Test Configuration

CLINICIANS_URL = "/api/auth/clinicians"
RETENTION_URL = "/api/auth/settings/retention"
PURGE_URL = "/api/auth/clinicians/purge"
SOME_ID = "00000000-0000-0000-0000-000000000001"

NEW_CLINICIAN_BODY = {
    "email": "new@example.com",
    "full_name": "New Clinician",
    "password": "clinician-password-1",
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

#region Administration Access Control Tests

@pytest.mark.parametrize("method, url, body", ADMIN_ENDPOINTS)
def test_admin_endpoints_without_a_token_return_401(client, method, url, body):
    """Verify that every administration endpoint rejects a request without credentials."""
    response = client.request(method, url, json=body)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("method, url, body", ADMIN_ENDPOINTS)
def test_admin_endpoints_with_a_garbage_token_return_401(
    client, bearer, method, url, body
):
    """Verify that every administration endpoint rejects a token that is not a valid JWT."""
    response = client.request(
        method,
        url,
        json=body,
        headers=bearer("not-a-jwt"),
    )

    assert response.status_code == 401


def test_admin_endpoint_with_a_non_bearer_scheme_returns_401(client):
    """Verify that an Authorization header that is not of the Bearer type is treated as missing."""
    response = client.get(
        CLINICIANS_URL,
        headers={"Authorization": "Basic YWRtaW46YWRtaW4="},
    )

    assert response.status_code == 401


def test_admin_endpoint_with_an_expired_token_returns_401(client, bearer, token_settings):
    """Verify that an administrator token past its expiry time is rejected."""
    token = create_access_token(
        uuid.uuid4(),
        "admin",
        token_settings,
        now=datetime.now(timezone.utc) - timedelta(hours=1),
    )

    assert client.get(CLINICIANS_URL, headers=bearer(token)).status_code == 401


def test_admin_endpoint_with_a_token_signed_with_another_key_returns_401(
    client, bearer
):
    """Verify that a token claiming the admin role but signed with another secret is rejected."""
    forged = create_access_token(
        uuid.uuid4(),
        "admin",
        TokenSettings(jwt_secret="b" * MIN_SECRET_LENGTH),
    )

    assert client.get(CLINICIANS_URL, headers=bearer(forged)).status_code == 401


def test_admin_endpoint_with_a_token_of_the_wrong_type_returns_401(
    client, bearer, token_settings
):
    """Verify that a validly signed token that is not an access token is rejected."""
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "admin",
            "type": "refresh",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        token_settings.jwt_secret,
        algorithm=token_settings.jwt_algorithm,
    )

    assert client.get(CLINICIANS_URL, headers=bearer(token)).status_code == 401


@pytest.mark.parametrize("method, url, body", ADMIN_ENDPOINTS)
def test_admin_endpoints_with_a_clinician_token_return_403(
    client, clinician_headers, method, url, body
):
    """Verify that every administration endpoint rejects a valid token of a clinician."""
    response = client.request(
        method,
        url,
        json=body,
        headers=clinician_headers,
    )

    assert response.status_code == 403


def test_forbidden_create_does_not_create_the_account(
    client, clinician_headers, admin_headers
):
    """Verify that a rejected creation request leaves the database unchanged."""
    client.post(
        CLINICIANS_URL,
        json=NEW_CLINICIAN_BODY,
        headers=clinician_headers,
    )

    emails = [
        item["email"]
        for item in client.get(
            CLINICIANS_URL,
            headers=admin_headers,
        ).json()
    ]
    assert "new@example.com" not in emails

#endregion