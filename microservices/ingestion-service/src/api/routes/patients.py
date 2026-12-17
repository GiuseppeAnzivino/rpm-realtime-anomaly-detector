"""API LAYER (PATIENT ROUTES)
    Description: Patient endpoints of the Ingestion-Service microservice.
    Responsibility: Exposes POST /patients to create a patient in IDLE state from a dataset record and GET /patients to list registered patients.
    Independence: Delegates the logic to the patient service; errors are translated by the exception handlers.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from fastapi import APIRouter, Depends, status

# Api layer
from api.dependencies import get_patient_service
from api.schemas import CreatePatientRequest, PatientResponse

# Business layer
from business.services import PatientService

#endregion

router = APIRouter(prefix="/patients", tags=["patients"])

#region Routes

@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient(
    body: CreatePatientRequest,
    service: PatientService = Depends(get_patient_service),
) -> PatientResponse:
    """Create a patient from a dataset record.

    Args:
        body: Record, signals and label of the new patient.
        service: Patient service.

    Returns:
        The created patient, in IDLE state.
    """
    patient = service.create_patient(body.record, body.signals, body.label)
    return PatientResponse.from_patient(patient)


@router.get("", response_model=list[PatientResponse], status_code=status.HTTP_200_OK)
def list_patients(
    service: PatientService = Depends(get_patient_service),
) -> list[PatientResponse]:
    """List all registered patients.

    Args:
        service: Patient service.

    Returns:
        List of registered patients.
    """
    patients = service.list_patients()
    return [PatientResponse.from_patient(patient) for patient in patients]

#endregion