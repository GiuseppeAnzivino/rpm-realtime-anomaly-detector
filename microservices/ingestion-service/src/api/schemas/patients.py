"""API LAYER (PATIENT SCHEMAS)
    Description: Request and response bodies of the patient endpoints.
    Responsibility: Validates the creation request (no extra fields, trimmed text, at least one signal, no duplicates) and serializes a patient.
    Independence: Depends only on Pydantic; the Patient model is imported only for type checking.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

# Third party
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

# Data layer
if TYPE_CHECKING:
    from data.models import Patient

#endregion

#region Types

RecordId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
SignalCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
PatientLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

#endregion

#region Request

class CreatePatientRequest(BaseModel):
    """Body of POST /patients."""

    model_config = ConfigDict(extra="forbid")

    record: RecordId
    signals: list[SignalCode] = Field(min_length=1)
    label: PatientLabel

    @field_validator("signals")
    @classmethod
    def reject_duplicate_signals(cls, signals: list[str]) -> list[str]:
        """Reject a selection that repeats a signal.

        Args:
            signals: Selected channel codes, already trimmed.

        Returns:
            The same list when it has no duplicates.

        Raises:
            ValueError: If a signal is repeated.
        """
        if len(set(signals)) != len(signals):
            raise ValueError("Signals must not contain duplicates")
        return signals

#endregion

#region Response

class PatientResponse(BaseModel):
    """A patient as returned by the API."""

    patient_id: UUID
    label: str
    dataset_source: str
    source_record: str
    signals: list[str]
    ingestion_state: str
    registered_at: datetime

    @classmethod
    def from_patient(cls, patient: Patient) -> PatientResponse:
        """Build the response from a patient.

        Args:
            patient: Persisted patient with its signals loaded.

        Returns:
            The serializable response.
        """
        return cls(
            patient_id=patient.patient_id,
            label=patient.label,
            dataset_source=patient.dataset_source,
            source_record=patient.source_record,
            signals=[signal.channel_code for signal in patient.signals],
            ingestion_state=patient.ingestion_state.value,
            registered_at=patient.registered_at,
        )

#endregion