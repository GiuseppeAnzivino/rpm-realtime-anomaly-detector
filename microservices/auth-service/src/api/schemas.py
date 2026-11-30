"""
PRESENTATION LAYER (AUTHENTICATION SCHEMAS)
Description: Request and response models of the authentication and clinician account endpoints of the Auth-Service microservice.
Responsibility: Defines and validates the JSON bodies of login, refresh, logout, clinician provisioning and retention settings.
Independence: Depends only on Pydantic.
"""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# Keep in sync with MIN_PASSWORD_LENGTH in business/admin_bootstrap.py
MIN_PASSWORD_LENGTH = 12
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

# Whitespace is trimmed from email and name only: the password must stay exactly
# as typed, because the login does not trim it either.
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=255, pattern=EMAIL_PATTERN),
]
FullName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
]


#region Request Models

class LoginRequest(BaseModel):
    """The credentials sent to the login endpoint."""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class LogoutRequest(BaseModel):
    """The refresh token sent to the logout endpoint."""

    refresh_token: str = Field(min_length=1)


class RefreshRequest(BaseModel):
    """The refresh token sent to the refresh endpoint."""

    refresh_token: str = Field(min_length=1)

#endregion


#region Response Models

class TokenResponse(BaseModel):
    """The tokens returned by a successful login or refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

#endregion


#region Clinician Account Models

class CreateClinicianRequest(BaseModel):
    """The data needed to create a clinician account."""

    # Unknown fields (for example "role") are rejected, never silently ignored
    model_config = ConfigDict(extra="forbid")

    email: Email
    full_name: FullName
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)


class UpdateClinicianRequest(BaseModel):
    """The fields of a clinician account that can be changed; at least one is required."""

    model_config = ConfigDict(extra="forbid")

    email: Email | None = None
    full_name: FullName | None = None
    password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH, max_length=128)

    @model_validator(mode="after")
    def _require_a_change(self) -> "UpdateClinicianRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Fields cannot be null")
        return self


class ClinicianResponse(BaseModel):
    """A clinician account as returned to administrators. Never includes the password."""

    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    revoked_at: datetime | None = None
    created_at: datetime

#endregion


#region Retention Settings Models

class RetentionSettingsRequest(BaseModel):
    """How long revoked clinician accounts are kept before being deleted; null disables the purge."""

    model_config = ConfigDict(extra="forbid")

    # Required but nullable: the body {} is rejected, {"revoked_retention_days": null} disables
    revoked_retention_days: int | None = Field(ge=1, le=3650)


class RetentionSettingsResponse(BaseModel):
    """The current retention period; null means the purge is disabled."""

    revoked_retention_days: int | None


class PurgeResponse(BaseModel):
    """How many revoked accounts a purge deleted."""

    deleted: int

#endregion