"""API LAYER (ASSIGNMENT SCHEMAS)
    Description: Request and response bodies of the clinician-patient assignment endpoints.
    Responsibility: Validates assignment requests and serializes assignment records.
    Independence: Depends only on Pydantic; the PatientAssignment model is imported only for type checking.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

# Third party
from pydantic import BaseModel, ConfigDict

# Data layer
if TYPE_CHECKING:
    from data.models import PatientAssignment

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

    patient_id: UUID
    clinician_id: UUID
    assigned_at: datetime

    @classmethod
    def from_assignment(cls, assignment: PatientAssignment) -> PatientAssignmentResponse:
        """Build the response from a persisted assignment.

        Args:
            assignment: Persisted PatientAssignment model.

        Returns:
            The serializable assignment response.
        """
        return cls(
            patient_id=assignment.patient_id,
            clinician_id=assignment.clinician_id,
            assigned_at=assignment.assigned_at,
        )


class ClinicianAssignmentListResponse(BaseModel):
    """Collection of assignments returned for a clinician or patient view."""

    assignments: list[PatientAssignmentResponse]

    @classmethod
    def from_assignments(
        cls,
        assignments: list[PatientAssignment],
    ) -> ClinicianAssignmentListResponse:
        """Build the collection response from persisted assignments.

        Args:
            assignments: Sequence or list of PatientAssignment models.

        Returns:
            The serializable list response.
        """
        return cls(
            assignments=[
                PatientAssignmentResponse.from_assignment(item) for item in assignments
            ]
        )


# endregion