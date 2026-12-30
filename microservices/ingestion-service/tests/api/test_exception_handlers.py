"""TEST SUITE (INTEGRATION TESTS)
    Description: Tests of the exception handlers.
    Responsibility: Verifies the HTTP status and message of every application exception raised by the endpoints.
    Independence: Application with in-memory database and overridden services for domain errors.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import uuid
from unittest.mock import Mock

# Third party
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

# API layer
from api.dependencies import get_patient_service

# Application exceptions
from exceptions import DataLayerError, DatasetUnreadableError

# Main
from main import create_app

# endregion

# region Handler Tests


def test_unknown_record_answers_404(client):
    """Verify that a record outside the catalog answers 404."""
    response = client.post(
        "/api/ingestion/patients",
        json={"record": "999", "signals": ["MLII"], "label": "Mario"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Dataset record not found"}


def test_unreadable_record_answers_503(api_session_factory):
    """Verify that an unreadable record answers 503."""
    app = create_app(session_factory=api_session_factory)
    service = Mock()
    service.create_patient.side_effect = DatasetUnreadableError("Record broken is unreadable")
    app.dependency_overrides[get_patient_service] = lambda: service

    with TestClient(app) as unreadable_client:
        response = unreadable_client.post(
            "/api/ingestion/patients",
            json={"record": "broken", "signals": ["MLII"], "label": "Mario"},
        )

    assert response.status_code == 503
    assert response.json() == {"detail": "Dataset record unavailable"}


def test_unknown_signal_answers_422(client):
    """Verify that a signal absent from the record answers 422 naming the signal."""
    response = client.post(
        "/api/ingestion/patients",
        json={"record": "100", "signals": ["ECG"], "label": "Mario"},
    )

    assert response.status_code == 422
    assert "ECG" in response.json()["detail"]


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
    assert response.json() == {"detail": "A patient with this label already exists"}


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


def test_data_layer_error_answers_500_without_leaking_details(api_session_factory):
    """Verify that DataLayerError maps to 500 without exposing internal DB details."""

    def fixture_failing_session():
        session = api_session_factory()

        def fixture_fail_flush():
            raise DataLayerError("secret SQL constraint failure") from SQLAlchemyError("boom")

        session.flush = fixture_fail_flush
        return session

    failing_client = TestClient(
        create_app(session_factory=fixture_failing_session)
    )

    response = failing_client.post(
        "/api/ingestion/patients",
        json={"record": "100", "signals": ["MLII"], "label": "Mario"},
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "Database operation failed"}
    assert "secret" not in response.text


# endregion