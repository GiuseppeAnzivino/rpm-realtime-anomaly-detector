"""TEST MODULE (CLINICIAN API INTEGRATION TESTS)
    Description: Validates clinician administration endpoints.
    Responsibility: Ensures clinician creation, listing, update and revocation behave correctly, including validation, conflict and not-found responses.
    Independence: Uses the shared API test client and its isolated SQLite database.
"""

import uuid
from types import SimpleNamespace

import pytest

from business.security import decode_access_token

#region Clinician Creation Endpoint Tests

def test_create_clinician_returns_201_without_password_data(
    client, admin_headers, clinicians_url, new_clinician_body
):
    """Verify that creation returns the new clinician and never exposes password data."""
    response = client.post(
        clinicians_url,
        json={**new_clinician_body, "email": "  New@Example.COM "},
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


def test_created_clinician_can_login(
    client, created_clinician, clinician_password, token_settings
):
    """Verify that the password chosen at creation works for login and the role is clinician."""
    response = client.post(
        "/api/auth/login",
        json={
            "email": "rossi@example.com",
            "password": clinician_password,
        },
    )

    assert response.status_code == 200
    assert (
        decode_access_token(response.json()["access_token"], token_settings)["role"]
        == "clinician"
    )


def test_create_clinician_with_a_duplicate_email_returns_409(
    client, admin_headers, clinicians_url, new_clinician_body
):
    """Verify that an already registered email is rejected, ignoring case."""
    response = client.post(
        clinicians_url,
        json={**new_clinician_body, "email": "MARIO@example.com"},
        headers=admin_headers,
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"email": "not-an-email"},
        {"password": "short"},
        {"role": "admin"},
    ],
    ids=["bad-email", "short-password", "role-not-allowed"],
)
def test_create_clinician_with_an_invalid_body_returns_422(
    client, admin_headers, clinicians_url, new_clinician_body, changes
):
    """Verify that invalid or unexpected fields, including a role, are rejected."""
    response = client.post(
        clinicians_url,
        json={**new_clinician_body, **changes},
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_create_clinician_without_a_name_returns_422(
    client, admin_headers, clinicians_url, new_clinician_body
):
    """Verify that a body without the full name is rejected."""
    body = {key: value for key, value in new_clinician_body.items() if key != "full_name"}

    response = client.post(
        clinicians_url,
        json=body,
        headers=admin_headers,
    )

    assert response.status_code == 422

#endregion

#region Clinician Listing Endpoint Tests

def test_list_returns_only_clinicians_ordered_by_name_without_password_data(
    client, admin_headers, clinicians_url, new_clinician_body
):
    """Verify that the list excludes administrators, includes disabled clinicians and is sorted by name."""
    client.post(
        clinicians_url,
        json={
            **new_clinician_body,
            "email": "alberti@example.com",
            "full_name": "Alberti",
        },
        headers=admin_headers,
    )

    response = client.get(clinicians_url, headers=admin_headers)

    assert response.status_code == 200
    assert [item["full_name"] for item in response.json()] == [
        "Alberti",
        "Disabled",
        "Mario",
    ]
    assert all(item["role"] == "clinician" for item in response.json())
    assert "password" not in response.text


def test_list_includes_the_creation_time(client, admin_headers, clinicians_url):
    """Verify that every listed clinician carries its creation time."""
    response = client.get(clinicians_url, headers=admin_headers)

    assert response.status_code == 200
    assert all(item["created_at"] for item in response.json())

#endregion

#region Clinician Update Endpoint Tests

def test_update_clinician_changes_the_name(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that a partial update changes only the given field and exposes no password data."""
    response = client.patch(
        f"{clinicians_url}/{created_clinician['user_id']}",
        json={"full_name": "Mario R."},
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Mario R."
    assert body["email"] == "rossi@example.com"
    assert "password" not in response.text


def test_update_clinician_changes_the_password(
    client,
    admin_headers,
    clinicians_url,
    created_clinician,
    new_password,
    clinician_password,
):
    """Verify that after a password update only the new password works for login."""
    client.patch(
        f"{clinicians_url}/{created_clinician['user_id']}",
        json={"password": new_password},
        headers=admin_headers,
    )

    new_login = client.post(
        "/api/auth/login",
        json={"email": "rossi@example.com", "password": new_password},
    )
    old_login = client.post(
        "/api/auth/login",
        json={"email": "rossi@example.com", "password": clinician_password},
    )
    assert new_login.status_code == 200
    assert old_login.status_code == 401


def test_update_clinician_with_an_email_in_use_returns_409(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that an email already used by another account is rejected."""
    response = client.patch(
        f"{clinicians_url}/{created_clinician['user_id']}",
        json={"email": "mario@example.com"},
        headers=admin_headers,
    )

    assert response.status_code == 409


def test_update_unknown_clinician_returns_404(client, admin_headers, clinicians_url):
    """Verify that updating a nonexistent account returns HTTP 404."""
    response = client.patch(
        f"{clinicians_url}/{uuid.uuid4()}",
        json={"full_name": "Nobody"},
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_update_an_administrator_returns_404(
    client, admin_headers, clinicians_url, admin_id
):
    """Verify that an administrator is not reachable through the clinician endpoints."""
    response = client.patch(
        f"{clinicians_url}/{admin_id}",
        json={"full_name": "Hacked"},
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_update_a_revoked_clinician_returns_409(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that a revoked account can no longer be modified."""
    client.post(
        f"{clinicians_url}/{created_clinician['user_id']}/revoke",
        headers=admin_headers,
    )

    response = client.patch(
        f"{clinicians_url}/{created_clinician['user_id']}",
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
    client, admin_headers, clinicians_url, created_clinician, body
):
    """Verify that empty, null, unexpected or invalid fields are rejected."""
    response = client.patch(
        f"{clinicians_url}/{created_clinician['user_id']}",
        json=body,
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_update_clinician_with_an_invalid_id_returns_422(
    client, admin_headers, clinicians_url
):
    """Verify that an identifier that is not a UUID is rejected."""
    response = client.patch(
        f"{clinicians_url}/not-a-uuid",
        json={"full_name": "X"},
        headers=admin_headers,
    )

    assert response.status_code == 422

#endregion

#region Clinician Revocation Endpoint Tests

def test_revoke_returns_204_and_marks_the_account(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that revocation disables the account and records the revocation time."""
    response = client.post(
        f"{clinicians_url}/{created_clinician['user_id']}/revoke",
        headers=admin_headers,
    )

    listed = [
        item
        for item in client.get(clinicians_url, headers=admin_headers).json()
        if item["email"] == "rossi@example.com"
    ]
    assert response.status_code == 204
    assert listed[0]["is_active"] is False
    assert listed[0]["revoked_at"] is not None


def test_revoke_closes_login_and_refresh(
    client, admin_headers, clinicians_url, created_clinician, clinician_password
):
    """Verify that a revoked clinician can neither log in nor refresh an existing session."""
    session_tokens = client.post(
        "/api/auth/login",
        json={
            "email": "rossi@example.com",
            "password": clinician_password,
        },
    ).json()

    client.post(
        f"{clinicians_url}/{created_clinician['user_id']}/revoke",
        headers=admin_headers,
    )

    login = client.post(
        "/api/auth/login",
        json={
            "email": "rossi@example.com",
            "password": clinician_password,
        },
    )
    refresh = client.post(
        "/api/auth/refresh",
        json={"refresh_token": session_tokens["refresh_token"]},
    )
    assert login.status_code == 401
    assert refresh.status_code == 401


def test_revoke_twice_returns_204_and_keeps_the_first_time(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that revoking again is idempotent and does not restart the purge period."""
    url = f"{clinicians_url}/{created_clinician['user_id']}/revoke"
    client.post(url, headers=admin_headers)

    first = [
        item["revoked_at"]
        for item in client.get(clinicians_url, headers=admin_headers).json()
        if item["email"] == "rossi@example.com"
    ]

    second_response = client.post(url, headers=admin_headers)

    second = [
        item["revoked_at"]
        for item in client.get(clinicians_url, headers=admin_headers).json()
        if item["email"] == "rossi@example.com"
    ]
    assert second_response.status_code == 204
    assert second == first


def test_revoke_unknown_clinician_returns_404(client, admin_headers, clinicians_url):
    """Verify that revoking a nonexistent account returns HTTP 404."""
    response = client.post(
        f"{clinicians_url}/{uuid.uuid4()}/revoke",
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_revoke_an_administrator_returns_404(
    client, admin_headers, clinicians_url, admin_id
):
    """Verify that an administrator can never be revoked through the clinician endpoints."""
    response = client.post(
        f"{clinicians_url}/{admin_id}/revoke",
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_revoke_notifies_the_gateway_only_the_first_time(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that the route announces the revocation once, even if repeated."""
    calls = []
    client.app.state.gateway_notifier = SimpleNamespace(notify_revoked=calls.append)
    url = f"{clinicians_url}/{created_clinician['user_id']}/revoke"

    client.post(url, headers=admin_headers)
    client.post(url, headers=admin_headers)

    assert calls == [uuid.UUID(created_clinician["user_id"])]


def test_revoke_of_an_unknown_clinician_does_not_notify(
    client, admin_headers, clinicians_url
):
    """Verify that nothing is announced when the account does not exist."""
    calls = []
    client.app.state.gateway_notifier = SimpleNamespace(notify_revoked=calls.append)

    client.post(
        f"{clinicians_url}/{uuid.uuid4()}/revoke",
        headers=admin_headers,
    )

    assert calls == []

#endregion

#region Clinician Deletion Endpoint Tests

def test_delete_a_revoked_clinician_returns_204_and_removes_the_account(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that a revoked clinician is deleted and no longer listed."""
    url = f"{clinicians_url}/{created_clinician['user_id']}"
    client.post(f"{url}/revoke", headers=admin_headers)

    response = client.delete(url, headers=admin_headers)

    emails = [
        item["email"] for item in client.get(clinicians_url, headers=admin_headers).json()
    ]
    assert response.status_code == 204
    assert response.content == b""
    assert "rossi@example.com" not in emails


def test_deleted_clinician_cannot_login(
    client, admin_headers, clinicians_url, created_clinician, clinician_password
):
    """Verify that the credentials of a deleted clinician are no longer accepted."""
    url = f"{clinicians_url}/{created_clinician['user_id']}"
    client.post(f"{url}/revoke", headers=admin_headers)
    client.delete(url, headers=admin_headers)

    response = client.post(
        "/api/auth/login",
        json={"email": "rossi@example.com", "password": clinician_password},
    )

    assert response.status_code == 401


def test_delete_a_clinician_that_is_not_revoked_returns_409(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that an active clinician cannot be deleted and stays listed."""
    response = client.delete(
        f"{clinicians_url}/{created_clinician['user_id']}",
        headers=admin_headers,
    )

    emails = [
        item["email"] for item in client.get(clinicians_url, headers=admin_headers).json()
    ]
    assert response.status_code == 409
    assert "rossi@example.com" in emails


def test_delete_twice_returns_404_the_second_time(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that deleting an already deleted account reports it as not found."""
    url = f"{clinicians_url}/{created_clinician['user_id']}"
    client.post(f"{url}/revoke", headers=admin_headers)
    client.delete(url, headers=admin_headers)

    response = client.delete(url, headers=admin_headers)

    assert response.status_code == 404


def test_delete_unknown_clinician_returns_404(client, admin_headers, clinicians_url):
    """Verify that deleting a nonexistent account returns HTTP 404."""
    response = client.delete(f"{clinicians_url}/{uuid.uuid4()}", headers=admin_headers)

    assert response.status_code == 404


def test_delete_an_administrator_returns_404(
    client, admin_headers, clinicians_url, admin_id
):
    """Verify that an administrator can never be deleted through the clinician endpoints."""
    response = client.delete(f"{clinicians_url}/{admin_id}", headers=admin_headers)

    assert response.status_code == 404


def test_delete_clinician_with_an_invalid_id_returns_422(
    client, admin_headers, clinicians_url
):
    """Verify that an identifier that is not a UUID is rejected."""
    response = client.delete(f"{clinicians_url}/not-a-uuid", headers=admin_headers)

    assert response.status_code == 422


def test_delete_requires_an_administrator(
    client, clinician_headers, clinicians_url, created_clinician
):
    """Verify that anonymous callers and clinicians cannot delete accounts."""
    url = f"{clinicians_url}/{created_clinician['user_id']}"

    anonymous = client.delete(url)
    as_clinician = client.delete(url, headers=clinician_headers)

    assert anonymous.status_code == 401
    assert as_clinician.status_code == 403


def test_delete_does_not_notify_the_gateway_again(
    client, admin_headers, clinicians_url, created_clinician
):
    """Verify that deletion does not repeat the revocation notice already sent."""
    calls = []
    client.app.state.gateway_notifier = SimpleNamespace(notify_revoked=calls.append)
    url = f"{clinicians_url}/{created_clinician['user_id']}"
    client.post(f"{url}/revoke", headers=admin_headers)

    client.delete(url, headers=admin_headers)

    assert calls == [uuid.UUID(created_clinician["user_id"])]

#endregion