"""API LAYER (PATIENT SCHEMAS)
    Description: Request and response bodies of the patient endpoints.
    Responsibility: Validates the creation request (no extra fields, trimmed text, at least one signal, no duplicates) and serializes a patient.
    Independence: Depends only on Pydantic and the Python standard library; zero coupling to data or business layers.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Iterable
from datetime import datetime
from enum import Enum
from typing import Annotated, Any
from uuid import UUID

# Third party
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

# endregion

# region Types

RecordId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
SignalCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
PatientLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

# endregion

# region Request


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


# endregion

# region Response


class PatientResponse(BaseModel):
    """A patient as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    patient_id: UUID
    label: str
    dataset_source: str
    source_record: RecordId
    signals: list[SignalCode]
    ingestion_state: str
    registered_at: datetime


    @model_validator(mode="before")
    @classmethod
    def _normalize_patient_source(cls, data: Any) -> Any:
        """Normalize ORM/object attributes before Pydantic validation."""
        if isinstance(data, dict):
            return data

        signals = getattr(data, "signals", None)
        state = getattr(data, "ingestion_state", None)

        needs_signals = isinstance(signals, Iterable) and not isinstance(
            signals, (str, bytes, dict)
        )
        needs_state = isinstance(state, Enum)

        if not (needs_signals or needs_state):
            return data

        normalized_signals: Any = signals
        if needs_signals:
            normalized_signals = [
                item.channel_code if hasattr(item, "channel_code") else item
                for item in signals
            ]

        normalized_state: Any = state
        if needs_state:
            normalized_state = state.value

        return {
            "patient_id": getattr(data, "patient_id"),
            "label": getattr(data, "label"),
            "dataset_source": getattr(data, "dataset_source"),
            "source_record": getattr(data, "source_record"),
            "signals": normalized_signals,
            "ingestion_state": normalized_state,
            "registered_at": getattr(data, "registered_at"),
        }


# endregion
