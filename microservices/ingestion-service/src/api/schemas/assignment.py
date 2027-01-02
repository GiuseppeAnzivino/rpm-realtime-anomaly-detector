"""API LAYER (ASSIGNMENT SCHEMAS)
    Description: Request and response bodies of the clinician-patient assignment endpoints.
    Responsibility: Validates assignment requests and serializes assignment records.
    Independence: Depends only on Pydantic and the Python standard library; zero coupling to data or business layers.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime
from uuid import UUID

# Third party
from pydantic import BaseModel, ConfigDict

# endregion

# region Request


class AssignClinicianRequest(BaseModel):
    """Body of an endpoint assigning a clinician to a patient."""

    model_config = ConfigDict(extra="forbid")

    clinician_id: UUID


# endregion

# region Response


class PatientAssignmentResponse(BaseModel):
    """A clinician-patient assignment as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    patient_id: UUID
    clinician_id: UUID
    assigned_at: datetime


class ClinicianAssignmentListResponse(BaseModel):
    """Collection of assignments returned for a clinician or patient view."""

    model_config = ConfigDict(from_attributes=True)

    assignments: list[PatientAssignmentResponse]

class PatientAssignmentListResponse(BaseModel):
    """Collection of assignments returned for a patient view."""

    model_config = ConfigDict(from_attributes=True)

    assignments: list[PatientAssignmentResponse]


# endregion
