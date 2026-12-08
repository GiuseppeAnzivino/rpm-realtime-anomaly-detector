"""TEST MODULE (AUTHENTICATION API INTEGRATION TESTS)
    Description: Validates login, refresh and logout endpoints.
    Responsibility: Ensures token issuance, refresh-token rotation and revocation,
    and the expected responses for invalid credentials and malformed requests.
    Independence: Uses the shared API test client and its isolated SQLite database.
"""

import pytest

from business.security import decode_access_token

#region Login Endpoint Tests

def test_login_returns_a_valid_access_token(
    client, token_settings, login_email, password, access_token_expires_in
):
    """Verify that successful login returns a valid bearer token and expected response fields."""
    response = client.post(
        "/api/auth/login",
        json={"email": login_email, "password": password},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == access_token_expires_in
    assert decode_access_token(body["access_token"], token_settings)["role"] == "clinician"


def test_login_returns_a_refresh_token(login_body):
    """Verify that successful login also returns a non-empty refresh token."""
    assert login_body["refresh_token"]


def test_login_email_is_case_insensitive(client, login_email, password):
    """Verify that the login endpoint accepts email addresses with different casing."""
    response = client.post(
        "/api/auth/login",
        json={"email": login_email.upper(), "password": password},
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    "case",
    ["wrong-password", "unknown-email", "disabled-account"],
)
def test_login_with_invalid_credentials_returns_401(
    client, case, password, login_email, disabled_email
):
    """Verify that incorrect credentials, unknown accounts, and disabled accounts return HTTP 401."""
    credentials = {
        "wrong-password": (login_email, "wrong-password"),
        "unknown-email": ("nobody@example.com", password),
        "disabled-account": (disabled_email, password),
    }[case]

    response = client.post(
        "/api/auth/login",
        json={"email": credentials[0], "password": credentials[1]},
    )
    assert response.status_code == 401


def test_wrong_password_and_unknown_email_give_the_same_answer(
    client, login_email, password
):
    """Verify that invalid passwords and unknown accounts produce identical responses."""
    wrong_password = client.post(
        "/api/auth/login",
        json={"email": login_email, "password": "wrong-password"},
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": password},
    )
    assert wrong_password.json() == unknown_email.json()


def test_login_with_invalid_body_returns_422(client, login_email):
    """Verify that requests missing required login fields are rejected with HTTP 422."""
    response = client.post(
        "/api/auth/login",
        json={"email": login_email},
    )
    assert response.status_code == 422

#endregion

#region Refresh Endpoint Tests

def test_refresh_returns_a_new_token_pair(
    client, login_body, token_settings, access_token_expires_in
):
    """Verify that refreshing returns a valid access token and a different refresh token."""
    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == access_token_expires_in
    assert body["refresh_token"] != login_body["refresh_token"]
    assert decode_access_token(body["access_token"], token_settings)["role"] == "clinician"


def test_refresh_with_a_reused_token_returns_401(client, login_body):
    """Verify that a refresh token that was already rotated is rejected with HTTP 401."""
    client.post(
        "/api/auth/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )

    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": login_body["refresh_token"]},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid refresh token"


def test_refresh_with_an_unknown_token_returns_401(client):
    """Verify that a refresh token that was never issued is rejected with HTTP 401."""
    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": "unknown"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid refresh token"


def test_refresh_without_a_token_returns_422(client):
    """Verify that a refresh request without a token is rejected with HTTP 422."""
    assert client.post("/api/auth/refresh", json={}).status_code == 422

#endregion

#region Logout Endpoint Tests

def test_logout_returns_204_and_revokes_the_refresh_token(client, login_body):
    """Verify that logout returns HTTP 204 and the revoked token can no longer be refreshed."""
    token = login_body["refresh_token"]

    logout = client.post("/api/auth/logout", json={"refresh_token": token})
    refresh = client.post("/api/auth/refresh", json={"refresh_token": token})

    assert logout.status_code == 204
    assert refresh.status_code == 401


def test_logout_twice_returns_204_both_times(client, login_body):
    """Verify that logging out twice with the same token is idempotent."""
    token = login_body["refresh_token"]

    first = client.post("/api/auth/logout", json={"refresh_token": token})
    second = client.post("/api/auth/logout", json={"refresh_token": token})

    assert first.status_code == 204
    assert second.status_code == 204


def test_logout_with_an_unknown_token_returns_204(client):
    """Verify that logging out with an unknown token still returns HTTP 204."""
    response = client.post(
        "/api/auth/logout",
        json={"refresh_token": "unknown"},
    )
    assert response.status_code == 204


def test_logout_without_a_token_returns_422(client):
    """Verify that a logout request without a token is rejected with HTTP 422."""
    assert client.post("/api/auth/logout", json={}).status_code == 422

#endregion