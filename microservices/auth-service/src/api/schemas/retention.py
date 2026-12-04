"""PRESENTATION LAYER (RETENTION SETTINGS SCHEMAS)
    Description: Request and response models for the Auth-Service retention management endpoints.
    Responsibility: Defines and validates retention configuration payloads and purge operation results.
    Independence: Depends only on Pydantic.
"""

from __future__ import annotations # Defer type annotation evaluation

from pydantic import BaseModel, ConfigDict, Field


#region Request Models

class RetentionSettingsRequest(BaseModel):
    """How long revoked clinician accounts are kept before being deleted; null disables the purge."""

    model_config = ConfigDict(extra="forbid")

    # Required but nullable: the body {} is rejected, {"revoked_retention_days": null} disables
    revoked_retention_days: int | None = Field(ge=1, le=3650)


#endregion

#region Response Models

class RetentionSettingsResponse(BaseModel):
    """The current retention period; null means the purge is disabled."""


    revoked_retention_days: int | None


class PurgeResponse(BaseModel):
    """How many revoked accounts a purge deleted."""

    deleted: int

#endregion