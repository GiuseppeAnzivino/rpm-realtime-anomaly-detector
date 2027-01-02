"""API LAYER (ASSIGNMENT ROUTES)
    Description: Clinician-patient assignment endpoints of the Ingestion-Service microservice.
    Responsibility: Exposes assignment creation, removal, and listing endpoints delegating to AssignmentService.
    Independence: Delegates the logic to AssignmentService; errors are translated by the exception handlers.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from uuid import UUID

# Third party
from fastapi import APIRouter, Depends, Response, status

# Api layer
from api.dependencies import get_assignment_service
from api.schemas import (
    AssignClinicianRequest,
    ClinicianAssignmentListResponse,
    PatientAssignmentResponse,
    PatientAssignmentListResponse
)

# Business layer
from business.services import AssignmentService

# endregion

router = APIRouter(prefix="/assignments", tags=["assignments"])

# region Assignment Routes


@router.post(
    "/patients/{patient_id}",
    response_model=PatientAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assign_clinician_to_patient(
    patient_id: UUID,
    body: AssignClinicianRequest,
    service: AssignmentService = Depends(get_assignment_service),
) -> PatientAssignmentResponse:
    """Assign a clinician to an existing patient.

    Args:
        patient_id: Unique identifier of the patient.
        body: Request payload containing the clinician identifier to assign.
        service: Assignment service resolved via dependency injection.

    Returns:
        The created clinician-patient assignment.
    """
    assignment = service.assign_clinician(patient_id, body.clinician_id)
    return PatientAssignmentResponse.model_validate(assignment)


@router.delete(
    "/patients/{patient_id}/clinicians/{clinician_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unassign_clinician_from_patient(
    patient_id: UUID,
    clinician_id: UUID,
    service: AssignmentService = Depends(get_assignment_service),
) -> Response:
    """Remove an existing clinician-to-patient assignment.

    Args:
        patient_id: Unique identifier of the patient.
        clinician_id: Unique identifier of the assigned clinician.
        service: Assignment service resolved via dependency injection.

    Returns:
        An empty 204 No Content response.
    """
    service.unassign_clinician(patient_id, clinician_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# endregion

# region Listing Routes

@router.get(
    "/clinicians/{clinician_id}",
    response_model=ClinicianAssignmentListResponse,
)
def list_assignments_for_clinician(
    clinician_id: UUID,
    service: AssignmentService = Depends(get_assignment_service),
) -> ClinicianAssignmentListResponse:
    """List assignments for a given clinician.

    Args:
        clinician_id: Unique identifier of the clinician.
        service: Assignment service resolved via dependency injection.

    Returns:
        Collection of assignments associated with the clinician.
    """
    assignments = list(service.list_assignments_for_clinician(clinician_id))
    items = [PatientAssignmentResponse.model_validate(item) for item in assignments]
    return ClinicianAssignmentListResponse(assignments=items)

@router.get(
    "/patients/{patient_id}",
    response_model=PatientAssignmentListResponse,
)
def list_assignments_for_patient(
    patient_id: UUID,
    service: AssignmentService = Depends(get_assignment_service),
) -> PatientAssignmentListResponse:
    assignments = list(service.list_assignments_for_patient(patient_id))
    items = [PatientAssignmentResponse.model_validate(item) for item in assignments]
    return PatientAssignmentListResponse(assignments=items)

# endregion
