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
    PatientResponse,
)

# Business layer
from business.services import AssignmentService

# endregion

router = APIRouter(prefix="/assignments", tags=["assignments"])

# region Routes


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
    """Assign a clinician to an existing patient."""
    assignment = service.assign_clinician(patient_id, body.clinician_id)
    return PatientAssignmentResponse.from_assignment(assignment)


@router.delete(
    "/patients/{patient_id}/clinicians/{clinician_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unassign_clinician_from_patient(
    patient_id: UUID,
    clinician_id: UUID,
    service: AssignmentService = Depends(get_assignment_service),
) -> Response:
    """Remove an existing clinician-to-patient assignment."""
    service.unassign_clinician(patient_id, clinician_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/clinicians/{clinician_id}",
    response_model=ClinicianAssignmentListResponse,
)
def list_assignments_for_clinician(
    clinician_id: UUID,
    service: AssignmentService = Depends(get_assignment_service),
) -> ClinicianAssignmentListResponse:
    """List assignments for a given clinician."""
    assignments = list(service.list_assignments_for_clinician(clinician_id))
    return ClinicianAssignmentListResponse.from_assignments(assignments)


@router.get(
    "/clinicians/{clinician_id}/patients",
    response_model=list[PatientResponse],
)
def list_patients_for_clinician(
    clinician_id: UUID,
    service: AssignmentService = Depends(get_assignment_service),
) -> list[PatientResponse]:
    """List patients assigned to a given clinician."""
    patients = service.list_patients_for_clinician(clinician_id)
    return [PatientResponse.from_patient(patient) for patient in patients]


# endregion