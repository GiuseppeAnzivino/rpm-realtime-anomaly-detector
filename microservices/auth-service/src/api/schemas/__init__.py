"""PRESENTATION LAYER (API SCHEMAS)
    Description: Central entrypoint for the Auth-Service API request and response schemas.
    Responsibility: Exposes the schemas used by the API endpoints through a unified package interface.
    Independence: Aggregates schema definitions from the API schema modules.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import
from .auth import (
    ClinicianResponse,
    CreateClinicianRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    UpdateClinicianRequest,
)
from .retention import (
    PurgeResponse,
    RetentionSettingsRequest,
    RetentionSettingsResponse,
)
from .tokens import TokenResponse

#endregion

__all__ = [
    "LoginRequest",
    "LogoutRequest",
    "RefreshRequest",
    "TokenResponse",
    "CreateClinicianRequest",
    "UpdateClinicianRequest",
    "ClinicianResponse",
    "RetentionSettingsRequest",
    "RetentionSettingsResponse",
    "PurgeResponse",
]