"""TEST SUITE (UNIT TESTS)
    Description: Tests of the exception handlers.
    Responsibility: Verifies the HTTP status and message of every application exception raised by the endpoints.
    Independence: Application with in-memory database and fake catalog.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid

#endregion

#region Handler Tests

def test_unknown_record_answers_404(client):
    """Verify that a record outside the catalog answers 404."""
    response = client.post(
        "/api/ingestion/patients",
        json={"record": "999", "signals": ["MLII"], "label": "Mario"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Dataset record not found"}


def test_unreadable_record_answers_503(client):
    """Verify that an unreadable record answers 503."""
    response = client.post(
        "/api/ingestion/patients",
        json={"record": "broken", "signals": ["MLII"], "label": "Mario"},
    )

    assert response.status_code == 503


def test_unknown_signal_answers_422(client):
    """Verify that a signal absent from the record answers 422 naming the signal."""
    response = client.post(
        "/api/ingestion/patients",
        json={"record": "100", "signals": ["ECG"], "label": "Mario"},
    )

    assert response.status_code == 422


def test_duplicate_label_answers_409(client):
    """Verify that a label already used, ignoring case and spaces, answers 409."""
    client.post(
        "/api/ingestion/patients",
        json={"record": "100", "signals": ["MLII"], "label": "Mario"},
    )

    response = client.post(
        "/api/ingestion/patients",
        json={"record": "100", "signals": ["V5"], "label": " mario "},
    )

    assert response.status_code == 409


def test_assign_to_unknown_patient_answers_404(client):
    """Verify that assigning a clinician to a non-existent patient answers 404."""
    unknown_patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()

    response = client.post(
        f"/api/ingestion/assignments/patients/{unknown_patient_id}",
        json={"clinician_id": str(clinician_id)},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Patient not found"}

def test_duplicate_assignment_answers_409(client):
    """Verify that assigning the same clinician twice to a patient answers 409."""
    created = client.post(
        "/api/ingestion/patients",
        json={"record": "100", "signals": ["MLII"], "label": "Mario"},
    )
    assert created.status_code in (200, 201)
    patient_id = created.json()["patient_id"]
    clinician_id = str(uuid.uuid4())

    first = client.post(
        f"/api/ingestion/assignments/patients/{patient_id}",
        json={"clinician_id": clinician_id},
    )
    assert first.status_code in (200, 201)

    duplicate = client.post(
        f"/api/ingestion/assignments/patients/{patient_id}",
        json={"clinician_id": clinician_id},
    )

    assert duplicate.status_code == 409
    assert duplicate.json() == {
        "detail": "This patient is already assigned to the selected clinician"
    }

#endregion