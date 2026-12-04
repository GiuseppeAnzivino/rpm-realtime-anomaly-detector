"""PRESENTATION LAYER (RETENTION SETTINGS ROUTES)
    Description: HTTP endpoints for managing clinician account retention settings.
    Responsibility: Handles retrieval and modification of the retention period, delegating the operations to the RetentionService.
    Independence: Delegates retention management operations to the business layer.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from fastapi import APIRouter, Depends

from api.schemas import (
    RetentionSettingsRequest,
    RetentionSettingsResponse,
)
from business.services import RetentionService

from .dependencies import get_retention_service, require_admin

#endregion

router = APIRouter()

#region Retention Settings Endpoints

@router.get(
    "/settings/retention",
    response_model=RetentionSettingsResponse,
    dependencies=[Depends(require_admin)],
)
def get_retention(
    service: RetentionService = Depends(get_retention_service),
) -> RetentionSettingsResponse:
    """
    Return how many days revoked accounts are kept; null means disabled.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator.
    """

    return RetentionSettingsResponse(
        revoked_retention_days=service.get_retention_days(),
    )


@router.put(
    "/settings/retention",
    response_model=RetentionSettingsResponse,
    dependencies=[Depends(require_admin)],
)
def put_retention(
    body: RetentionSettingsRequest,
    service: RetentionService = Depends(get_retention_service),
) -> RetentionSettingsResponse:
    """
    Set the retention period of revoked accounts, or disable the purge with null.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator.
    """

    days = service.set_retention_days(body.revoked_retention_days)

    return RetentionSettingsResponse(revoked_retention_days=days)

#endregion