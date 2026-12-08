"""TEST MODULE (RETENTION API INTEGRATION TESTS)
    Description: Validates retention settings and clinician purge endpoints.
    Responsibility: Ensures that retention configuration is stored correctly
    and that purge deletes only clinicians whose revocation period has expired.
    Independence: Uses the shared API test client and its isolated SQLite database.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from data.repositories import UserRepository

#region Retention Settings Endpoint Tests

def test_retention_is_disabled_by_default(client, admin_headers, retention_url):
    """Verify that the retention period is null until an administrator sets it."""
    response = client.get(retention_url, headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {"revoked_retention_days": None}


def test_put_retention_stores_the_value(client, admin_headers, retention_url):
    """Verify that a new retention period is returned and read back."""
    put = client.put(
        retention_url,
        json={"revoked_retention_days": 30},
        headers=admin_headers,
    )
    get = client.get(retention_url, headers=admin_headers)

    assert put.status_code == 200
    assert put.json() == {"revoked_retention_days": 30}
    assert get.json() == {"revoked_retention_days": 30}


def test_put_retention_with_null_disables_the_purge(
    client, admin_headers, retention_url
):
    """Verify that null disables the purge after a period had been set."""
    client.put(
        retention_url,
        json={"revoked_retention_days": 30},
        headers=admin_headers,
    )

    put = client.put(
        retention_url,
        json={"revoked_retention_days": None},
        headers=admin_headers,
    )

    assert put.json() == {"revoked_retention_days": None}
    assert client.get(retention_url, headers=admin_headers).json() == {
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
def test_put_retention_with_an_invalid_body_returns_422(
    client, admin_headers, retention_url, body
):
    """Verify that missing, out-of-range, non-numeric or unexpected values are rejected."""
    response = client.put(retention_url, json=body, headers=admin_headers)

    assert response.status_code == 422

#endregion

#region Purge Endpoint Tests

def test_purge_with_retention_disabled_deletes_nothing(
    client, admin_headers, clinicians_url, purge_url, created_clinician
):
    """Verify that the purge does nothing while no retention period is configured."""
    client.post(
        f"{clinicians_url}/{created_clinician['user_id']}/revoke",
        headers=admin_headers,
    )

    response = client.post(purge_url, headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {"deleted": 0}


def test_purge_deletes_only_the_expired_revoked_clinicians(
    client,
    admin_headers,
    clinicians_url,
    retention_url,
    purge_url,
    new_clinician_body,
    created_clinician,
):
    """Verify that only the clinician revoked longer ago than the retention is deleted.

    The revocation time of the old account is moved back directly in the
    database, because the clock of the service cannot be injected through HTTP.
    """
    recent = client.post(
        clinicians_url,
        json={
            **new_clinician_body,
            "email": "bianchi@example.com",
            "full_name": "Bianchi",
        },
        headers=admin_headers,
    ).json()

    for account in (created_clinician, recent):
        client.post(
            f"{clinicians_url}/{account['user_id']}/revoke",
            headers=admin_headers,
        )

    with client.app.state.session_factory() as session:
        UserRepository(session).set_revoked(
            uuid.UUID(created_clinician["user_id"]),
            datetime.now(timezone.utc) - timedelta(days=40),
        )

    client.put(
        retention_url,
        json={"revoked_retention_days": 30},
        headers=admin_headers,
    )

    response = client.post(purge_url, headers=admin_headers)

    emails = [
        item["email"]
        for item in client.get(clinicians_url, headers=admin_headers).json()
    ]
    assert response.json() == {"deleted": 1}
    assert "rossi@example.com" not in emails
    assert "bianchi@example.com" in emails

#endregion