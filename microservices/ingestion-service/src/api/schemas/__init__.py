"""API LAYER (SCHEMAS PACKAGE)
    Description: Request and response bodies of the Ingestion-Service API.
    Responsibility: Re-exports the assignment, patient, and dataset record schemas.
    Independence: Depends only on Pydantic.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Api layer
from api.schemas.assignment import (
    AssignClinicianRequest,
    ClinicianAssignmentListResponse,
    PatientAssignmentResponse,
)
from api.schemas.patients import CreatePatientRequest, PatientResponse
from api.schemas.records import (
    DatasetRecordResponse,
    SeedProgressResponse,
    SignalInfoResponse,
)

# endregion

__all__ = [
    "AssignClinicianRequest",
    "ClinicianAssignmentListResponse",
    "CreatePatientRequest",
    "DatasetRecordResponse",
    "PatientAssignmentResponse",
    "PatientResponse",
    "SeedProgressResponse",
    "SignalInfoResponse",
]