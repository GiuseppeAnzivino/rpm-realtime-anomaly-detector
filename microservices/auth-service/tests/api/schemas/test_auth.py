"""TEST SUITE (AUTHENTICATION AND CLINICIAN SCHEMA TESTS)
    Description: Verifies the validation rules of the authentication and clinician account Pydantic schemas.
    Responsibility: Ensures login, refresh and logout requests reject missing or empty values, clinician creation and update requests
                    enforce validation constraints, and clinician responses expose only the expected account information.
    Independence: Isolated unit tests that validate schema behavior without requiring application startup, database access, or external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

import pytest
from pydantic import ValidationError

from datetime import datetime, timezone

from api.schemas import (
    ClinicianResponse,
    CreateClinicianRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    UpdateClinicianRequest,
)
from api.schemas.auth import MIN_PASSWORD_LENGTH

#endregion


VALID_CLINICIAN = {
    "email": "doc@example.com",
    "full_name": "Dr Who",
    "password": "p" * MIN_PASSWORD_LENGTH,
}

#region Structure Test

@pytest.mark.parametrize(
    "model, data",
    [
        (LoginRequest, {"email": "mario@example.com", "password": "secret"}),
        (LogoutRequest, {"refresh_token": "token"}),
        (RefreshRequest, {"refresh_token": "token"}),
    ],
    ids=["login", "logout", "refresh"],
)
def test_authentication_requests_reject_extra_fields(model, data):
    """Verify that unexpected fields are rejected instead of being silently ignored."""
    with pytest.raises(ValidationError):
        model(**data, role="admin")

#endregion

#region Login Request Validation Tests

def test_login_request_requires_email_and_password():
    """Verify that a login request cannot be created without a password."""
    with pytest.raises(ValidationError):
        LoginRequest(email="mario@example.com")


def test_login_request_rejects_an_empty_password():
    """Verify that an empty password is rejected during schema validation."""
    with pytest.raises(ValidationError):
        LoginRequest(email="mario@example.com", password="")

#endregion

#region Refresh Request Validation Tests

def test_refresh_request_accepts_a_token():
    """Verify that a refresh request keeps the supplied refresh token."""
    assert RefreshRequest(refresh_token="abc").refresh_token == "abc"


def test_refresh_request_requires_the_token():
    """Verify that a refresh request cannot be created without a refresh token."""
    with pytest.raises(ValidationError):
        RefreshRequest()


def test_refresh_request_rejects_an_empty_token():
    """Verify that an empty refresh token is rejected during schema validation."""
    with pytest.raises(ValidationError):
        RefreshRequest(refresh_token="")

#endregion

#region Logout Request Validation Tests

def test_logout_request_accepts_a_token():
    """Verify that a logout request keeps the supplied refresh token."""
    assert LogoutRequest(refresh_token="abc").refresh_token == "abc"


def test_logout_request_requires_the_token():
    """Verify that a logout request cannot be created without a refresh token."""
    with pytest.raises(ValidationError):
        LogoutRequest()


def test_logout_request_rejects_an_empty_token():
    """Verify that an empty refresh token is rejected during schema validation."""
    with pytest.raises(ValidationError):
        LogoutRequest(refresh_token="")

#endregion

#region Create Clinician Validation Tests

def test_create_clinician_accepts_valid_data():
    """Verify that a request with valid email, name and password is accepted."""
    request = CreateClinicianRequest(**VALID_CLINICIAN)
    assert request.email == "doc@example.com"
    assert request.full_name == "Dr Who"


def test_create_clinician_trims_email_and_name():
    """Verify that surrounding whitespace is removed from the email and the full name."""
    request = CreateClinicianRequest(
        **{**VALID_CLINICIAN, "email": "  doc@example.com ", "full_name": " Dr Who "}
    )
    assert request.email == "doc@example.com"
    assert request.full_name == "Dr Who"


def test_create_clinician_keeps_the_password_untouched():
    """Verify that the password is not trimmed, so it matches what the user types at login."""
    password = " " + "p" * MIN_PASSWORD_LENGTH + " "
    request = CreateClinicianRequest(**{**VALID_CLINICIAN, "password": password})
    assert request.password == password


def test_create_clinician_rejects_a_role_field():
    """Verify that a role cannot be supplied, so this endpoint can never create an admin."""
    with pytest.raises(ValidationError):
        CreateClinicianRequest(**VALID_CLINICIAN, role="admin")


def test_create_clinician_rejects_a_short_password():
    """Verify that a password shorter than the minimum length is rejected."""
    with pytest.raises(ValidationError):
        CreateClinicianRequest(
            **{**VALID_CLINICIAN, "password": "p" * (MIN_PASSWORD_LENGTH - 1)}
        )

def test_login_request_accepts_the_maximum_lengths():
    """Verify that an email of 255 characters and a password of 128 are accepted."""
    request = LoginRequest(email="a" * 255, password="p" * 128)

    assert len(request.email) == 255
    assert len(request.password) == 128


@pytest.mark.parametrize(
    "field, value",
    [("email", "a" * 256), ("email", "ab"), ("password", "p" * 129)],
    ids=["email-too-long", "email-too-short", "password-too-long"],
)
def test_login_request_rejects_values_outside_the_length_limits(field, value):
    """Verify that the login fields respect the length limits of the schema."""
    data = {"email": "mario@example.com", "password": "secret"}
    data[field] = value

    with pytest.raises(ValidationError):
        LoginRequest(**data)


def test_create_clinician_accepts_the_maximum_lengths():
    """Verify that email, name and password at their maximum length are accepted."""
    request = CreateClinicianRequest(
        email="a" * 243 + "@example.com",
        full_name="n" * 255,
        password="p" * 128,
    )

    assert len(request.email) == 255
    assert len(request.full_name) == 255


@pytest.mark.parametrize(
    "field, value",
    [
        ("email", "a" * 244 + "@example.com"),
        ("full_name", "n" * 256),
        ("password", "p" * 129),
    ],
    ids=["email-too-long", "name-too-long", "password-too-long"],
)
def test_create_clinician_rejects_values_over_the_maximum_length(field, value):
    """Verify that email, name and password longer than their limit are rejected."""
    data = {
        "email": "mario@example.com",
        "full_name": "Mario Rossi",
        "password": "p" * 12,
    }
    data[field] = value

    with pytest.raises(ValidationError):
        CreateClinicianRequest(**data)

@pytest.mark.parametrize("email", ["plain", "a@b", "a b@c.com", "@c.com"])
def test_create_clinician_rejects_a_malformed_email(email):
    """Verify that malformed email addresses are rejected."""
    with pytest.raises(ValidationError):
        CreateClinicianRequest(**{**VALID_CLINICIAN, "email": email})


def test_create_clinician_rejects_a_blank_full_name():
    """Verify that a full name made only of spaces is rejected after trimming."""
    with pytest.raises(ValidationError):
        CreateClinicianRequest(**{**VALID_CLINICIAN, "full_name": "   "})


def test_create_clinician_requires_every_field():
    """Verify that email, full name and password are all required."""
    with pytest.raises(ValidationError):
        CreateClinicianRequest(email="doc@example.com", full_name="Dr Who")

#endregion

#region Update Clinician Validation Tests

def test_update_clinician_accepts_a_single_field():
    """Verify that changing only one field is allowed."""
    assert UpdateClinicianRequest(full_name="New Name").full_name == "New Name"


def test_update_clinician_trims_the_email():
    """Verify that the email is trimmed on update as well."""
    assert UpdateClinicianRequest(email=" doc@example.com ").email == "doc@example.com"


def test_update_clinician_rejects_an_empty_body():
    """Verify that a request changing nothing is rejected."""
    with pytest.raises(ValidationError):
        UpdateClinicianRequest()


def test_update_clinician_rejects_null_fields():
    """Verify that a field explicitly set to null is rejected."""
    with pytest.raises(ValidationError):
        UpdateClinicianRequest(email=None)


def test_update_clinician_rejects_a_short_password():
    """Verify that a new password shorter than the minimum length is rejected."""
    with pytest.raises(ValidationError):
        UpdateClinicianRequest(password="short")


def test_update_clinician_rejects_is_active():
    """Verify that the active flag cannot be changed here: only revocation disables an account."""
    with pytest.raises(ValidationError):
        UpdateClinicianRequest(is_active=False)


def test_update_clinician_rejects_a_role_field():
    """Verify that the role cannot be changed through this endpoint."""
    with pytest.raises(ValidationError):
        UpdateClinicianRequest(role="admin")

#endregion

#region Clinician Response Tests

def test_clinician_response_has_no_password_field():
    """Verify that the response model cannot carry a password or its hash."""
    assert "password" not in ClinicianResponse.model_fields
    assert "password_hash" not in ClinicianResponse.model_fields


def test_clinician_response_revoked_at_defaults_to_none():
    """Verify that an active account has no revocation time."""
    response = ClinicianResponse(
        user_id="6f0c1c52-9a5b-4a52-8d0e-3f6c6d3b1a11",
        email="doc@example.com",
        full_name="Dr Who",
        role="clinician",
        is_active=True,
        created_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
    )
    assert response.revoked_at is None


def test_clinician_response_requires_created_at():
    """Verify that the creation time is mandatory, so the response can never omit it."""
    with pytest.raises(ValidationError):
        ClinicianResponse(
            user_id="6f0c1c52-9a5b-4a52-8d0e-3f6c6d3b1a11",
            email="doc@example.com",
            full_name="Dr Who",
            role="clinician",
            is_active=True,
        )

#endregion