"""TEST SUITE (UNIT TESTS)
    Description: Tests of the patient schemas.
    Responsibility: Verifies the validation of the creation request and the conversion of a patient into the response.
    Independence: No database needed beyond the in-memory patient factory.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest
from pydantic import ValidationError

# Api layer
from api.schemas.patients import CreatePatientRequest, PatientResponse

#endregion

#region Request Tests

def test_request_trims_the_text_fields():
    """Verify that record, signals and label lose their surrounding spaces."""
    request = CreatePatientRequest(record=" 100 ", signals=[" MLII "], label=" Mario ")

    assert (request.record, request.signals, request.label) == ("100", ["MLII"], "Mario")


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
    """Verify that empty, incomplete, oversized or extra-field bodies are rejected."""
    with pytest.raises(ValidationError):
        CreatePatientRequest(**body)

#endregion

#region Response Tests

def test_response_from_patient(build_patient, session):
    """Verify that the response exposes the signal codes and the state as text."""
    patient = build_patient(label="Mario", signals=("V1", "MLII"))
    session.add(patient)
    session.commit()

    response = PatientResponse.from_patient(patient)

    assert response.label == "Mario"
    assert response.signals == ["MLII", "V1"]
    assert response.ingestion_state == "IDLE"
    assert response.patient_id == patient.patient_id

#endregion