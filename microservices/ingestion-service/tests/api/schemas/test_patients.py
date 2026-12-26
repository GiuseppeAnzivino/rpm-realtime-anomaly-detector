"""TEST SUITE (UNIT TESTS)
    Description: Tests of the patient schemas.
    Responsibility: Verifies request validation/trimming and PatientResponse normalization/serialization.
    Independence: Pure unit tests; no database, ORM, or external services required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

# Third party
import pytest
from pydantic import ValidationError

# Api layer
from api.schemas.patients import CreatePatientRequest, PatientResponse

# Data layer
from data.enums import IngestionState

# endregion

# region Fixtures


@pytest.fixture
def fixture_patient_payload() -> dict[str, object]:
    """Provide a valid base mapping representing a patient record."""
    return {
        "patient_id": uuid4(),
        "label": "Mario Rossi",
        "dataset_source": "mitdb",
        "source_record": "100",
        "signals": ["MLII", "V5"],
        "ingestion_state": IngestionState.IDLE.value,
        "registered_at": datetime(2026, 1, 15, 10, 30, tzinfo=timezone.utc),
    }


# endregion

# region Request Tests


def test_request_trims_whitespace_and_keeps_valid_fields():
    """Verify that record, signals, and label lose surrounding whitespace."""
    request = CreatePatientRequest(record=" 100 ", signals=[" MLII ", " V5 "], label=" Mario ")

    assert (request.record, request.signals, request.label) == ("100", ["MLII", "V5"], "Mario")


def test_request_accepts_boundary_lengths_and_multiple_signals():
    """Verify boundary string lengths allowed by RecordId, SignalCode, and PatientLabel."""
    request = CreatePatientRequest(
        record="r" * 50,
        signals=["s" * 20, "t"],
        label="L" * 100,
    )

    assert len(request.record) == 50
    assert len(request.signals[0]) == 20
    assert len(request.label) == 100


def test_request_rejects_duplicate_signals_after_trimming():
    """Verify duplicate signal codes are rejected even after whitespace stripping."""
    with pytest.raises(ValidationError, match="Signals must not contain duplicates"):
        CreatePatientRequest(record="100", signals=["MLII", " MLII "], label="Mario")


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"record": "100", "signals": ["MLII"]},
        {"record": "100", "signals": [], "label": "Mario"},
        {"record": "100", "signals": ["MLII", "MLII"], "label": "Mario"},
        {"record": "100", "signals": ["MLII"], "label": "   "},
        {"record": "", "signals": ["MLII"], "label": "Mario"},
        {"record": "100", "signals": ["MLII"], "label": "x" * 101},
        {"record": "r" * 51, "signals": ["MLII"], "label": "Mario"},
        {"record": "100", "signals": ["s" * 21], "label": "Mario"},
        {"record": "100", "signals": ["MLII"], "label": "Mario", "extra": 1},
    ],
)
def test_request_rejects_invalid_bodies(body):
    """Verify missing, empty, duplicate, oversized, or extra-field bodies are rejected."""
    with pytest.raises(ValidationError):
        CreatePatientRequest(**body)


# endregion

# region Response Tests


def test_response_validates_from_dict(fixture_patient_payload: dict[str, object]):
    """Verify PatientResponse serializes a valid mapping and trims source_record."""
    payload = dict(fixture_patient_payload)
    payload["patient_id"] = str(payload["patient_id"])
    payload["source_record"] = " 100 "
    payload["signals"] = ["MLII", "V1"]

    response = PatientResponse.model_validate(payload)

    assert response.patient_id == UUID(payload["patient_id"])
    assert response.source_record == "100"
    assert response.signals == ["MLII", "V1"]
    assert response.ingestion_state == "IDLE"
    assert response.registered_at == payload["registered_at"]


@pytest.mark.parametrize("state", list(IngestionState))
def test_response_normalizes_orm_like_signals_and_enum_state(
    fixture_patient_payload: dict[str, object],
    state: IngestionState,
):
    """Verify channel_code items and IngestionState values are normalized before validation."""
    patient = SimpleNamespace(
        **{
            **fixture_patient_payload,
            "label": "Mario",
            "source_record": " 101 ",
            "signals": [SimpleNamespace(channel_code="V1"), SimpleNamespace(channel_code="MLII")],
            "ingestion_state": state,
        }
    )

    response = PatientResponse.model_validate(patient)

    assert response.patient_id == patient.patient_id
    assert response.label == "Mario"
    assert response.source_record == "101"
    assert response.signals == ["V1", "MLII"]
    assert response.ingestion_state == state.value


def test_response_normalizes_plain_list_signals_without_enum(
    fixture_patient_payload: dict[str, object],
):
    """Verify plain string signals and string ingestion_state remain valid."""
    patient = SimpleNamespace(**fixture_patient_payload)

    response = PatientResponse.model_validate(patient)

    assert response.signals == ["MLII", "V5"]
    assert response.ingestion_state == "IDLE"


def test_response_passes_through_non_iterable_or_missing_signals(
    fixture_patient_payload: dict[str, object],
):
    """Verify non-iterable signals do not crash the pre-validator and fail cleanly at type check."""
    patient = SimpleNamespace(**{**fixture_patient_payload, "signals": None})

    with pytest.raises(ValidationError):
        PatientResponse.model_validate(patient)


@pytest.mark.parametrize(
    "overrides",
    [
        {"patient_id": "not-a-uuid"},
        {"source_record": "   "},
        {"source_record": "r" * 51},
        {"registered_at": "not-a-datetime"},
    ],
)
def test_response_rejects_invalid_source_record_or_uuid(
    fixture_patient_payload: dict[str, object],
    overrides: dict[str, object],
):
    """Verify invalid identifiers, timestamps, or lengths are rejected during validation."""
    patient = SimpleNamespace(**{**fixture_patient_payload, **overrides})

    with pytest.raises(ValidationError):
        PatientResponse.model_validate(patient)


def test_response_rejects_missing_required_attributes_on_object():
    """Verify objects missing required attributes raise ValidationError."""
    incomplete = SimpleNamespace(label="Mario")

    with pytest.raises(ValidationError):
        PatientResponse.model_validate(incomplete)


# endregion
