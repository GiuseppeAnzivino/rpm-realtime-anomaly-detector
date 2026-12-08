"""PRESENTATION LAYER (CLINICIAN ACCOUNT ROUTES)
    Description: HTTP endpoints for clinician account administration.
    Responsibility: Handles clinician listing, creation, updates, revocation and purge operations, translating business errors into HTTP status codes.
    Independence: Delegates account management operations to the ClinicianService.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

import uuid

from fastapi import APIRouter, Depends, HTTPException

from api.schemas import (
    ClinicianResponse,
    CreateClinicianRequest,
    PurgeResponse,
    UpdateClinicianRequest,
)
from business.services import ClinicianService, RetentionService
from data.models import User
from exceptions import (
    AccountRevokedError,
    AccountNotRevokedError,
    DuplicateEmailError,
    UserNotFoundError,
)

from .dependencies import get_clinician_service, get_retention_service, require_admin

#endregion

router = APIRouter()

#region Clinician Account Helpers

def _to_response(user: User) -> ClinicianResponse:
    """
    Convert a user entity into the response returned to administrators.

    The password hash is never copied.
    """

    return ClinicianResponse(
        user_id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        revoked_at=user.revoked_at,
        created_at=user.created_at,
    )

#endregion

#region Clinician Account Listing Endpoints

@router.get(
    "/clinicians",
    response_model=list[ClinicianResponse],
    dependencies=[Depends(require_admin)],
)
def list_clinicians(
    service: ClinicianService = Depends(get_clinician_service),
) -> list[ClinicianResponse]:
    """
    List all clinician accounts, including revoked ones.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator.
    """

    return [_to_response(user) for user in service.list_clinicians()]

#endregion

#region Clinician Account Creation Endpoints

@router.post(
    "/clinicians",
    response_model=ClinicianResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_clinician(
    body: CreateClinicianRequest,
    service: ClinicianService = Depends(get_clinician_service),
) -> ClinicianResponse:
    """
    Create a clinician account.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator;
            409 if the email is already registered.
    """

    try:
        user = service.create(body.email, body.full_name, body.password)
    except DuplicateEmailError:
        raise HTTPException(
            status_code=409,
            detail="A user with this email already exists",
        )

    return _to_response(user)

#endregion

#region Clinician Account Updating Endpoints

@router.patch(
    "/clinicians/{user_id}",
    response_model=ClinicianResponse,
    dependencies=[Depends(require_admin)],
)
def update_clinician(
    user_id: uuid.UUID,
    body: UpdateClinicianRequest,
    service: ClinicianService = Depends(get_clinician_service),
) -> ClinicianResponse:
    """
    Change the name, email and/or password of a clinician account.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator;
            404 if the clinician does not exist; 409 if the account is
            revoked or the new email is already registered.
    """

    try:
        user = service.update(
            user_id,
            email=body.email,
            full_name=body.full_name,
            password=body.password,
        )
    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Clinician not found",
        )
    except AccountRevokedError:
        raise HTTPException(
            status_code=409,
            detail="A revoked account cannot be modified",
        )
    except DuplicateEmailError:
        raise HTTPException(
            status_code=409,
            detail="A user with this email already exists",
        )

    return _to_response(user)

#endregion

#region Clinician Account Revocation Endpoints

@router.post(
    "/clinicians/{user_id}/revoke",
    status_code=204,
    dependencies=[Depends(require_admin)],
)
def revoke_clinician(
    user_id: uuid.UUID,
    service: ClinicianService = Depends(get_clinician_service),
) -> None:
    """
    Revoke a clinician account.

    Idempotent: revoking an already revoked account still returns 204.
    The access tokens already issued stay valid until they expire.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator;
            404 if the clinician does not exist.
    """

    try:
        service.revoke(user_id)
    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Clinician not found",
        )

#endregion

#region Clinician Account Deletion Endpoints

@router.delete(
    "/clinicians/{user_id}",
    status_code=204,
    dependencies=[Depends(require_admin)],
)
def delete_clinician(
    user_id: uuid.UUID,
    service: ClinicianService = Depends(get_clinician_service),
) -> None:
    """
    Permanently delete a revoked clinician account.

    The account must have been revoked first. Its refresh tokens are
    deleted together with it.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator;
            404 if the clinician does not exist; 409 if the account
            has not been revoked yet.
    """

    try:
        service.delete(user_id)
    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Clinician not found",
        )
    except AccountNotRevokedError:
        raise HTTPException(
            status_code=409,
            detail="An account must be revoked before it can be deleted",
        )

#endregion

#region Clinician Account Purge Endpoints

@router.post(
    "/clinicians/purge",
    response_model=PurgeResponse,
    dependencies=[Depends(require_admin)],
)
def purge_clinicians(
    service: RetentionService = Depends(get_retention_service),
) -> PurgeResponse:
    """
    Delete revoked clinicians whose retention period has expired.

    Does nothing when the retention period is disabled.

    Raises:
        HTTPException: 401 or 403 if the caller is not an administrator.
    """

    return PurgeResponse(deleted=service.purge())

#endregion