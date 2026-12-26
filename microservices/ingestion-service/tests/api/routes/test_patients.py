"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for patient routes.
    Responsibility: Verifies HTTP status codes, request/response payloads, and delegation
    to PatientService for patient creation and listing endpoints.
    Independence: Overrides get_patient_service; no database or external services required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
import uuid

# Third party
from fastapi import FastAPI, status
from fastapi.testclient import TestClient
import pytest

# Api layer
from api.dependencies import get_patient_service
from api.routes.patients import router

# Business layer
from business.services import PatientService

# Data layer
from data.enums import IngestionState

# endregion

# region Fixtures


@pytest.fixture(name="patient_service")
def fixture_patient_service() -> MagicMock:
    """Create a mocked PatientService."""
    return MagicMock(spec=PatientService)


@pytest.fixture(name="client")
def fixture_client(patient_service: MagicMock) -> TestClient:
    """Create a FastAPI TestClient with overridden patient service dependency."""
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_patient_service] = lambda: patient_service
    return TestClient(app)


# endregion

# region Creation Route Tests


def test_create_patient_returns_201_and_payload(
    client: TestClient,
    patient_service: MagicMock,
):
    """Verify POST /patients creates a patient and returns 201 with serialized payload."""
    patient_id = uuid.uuid4()
    registered_at = datetime(2026, 12, 17, 15, 30, 0, tzinfo=timezone.utc)

    patient_service.create_patient.return_value = SimpleNamespace(
        patient_id=patient_id,
        label="Patient 1",
        dataset_source="MIT-BIH Arrhythmia",
        source_record="100",
        signals=[SimpleNamespace(channel_code="MLII"), SimpleNamespace(channel_code="V5")],
        ingestion_state=IngestionState.IDLE,
        registered_at=registered_at,
    )

    response = client.post(
        "/patients",
        json={"record": "100", "signals": ["MLII", "V5"], "label": "Patient 1"},
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == {
        "patient_id": str(patient_id),
        "label": "Patient 1",
        "dataset_source": "MIT-BIH Arrhythmia",
        "source_record": "100",
        "signals": ["MLII", "V5"],
        "ingestion_state": IngestionState.IDLE.value,
        "registered_at": "2026-12-17T15:30:00Z",
    }
    patient_service.create_patient.assert_called_once_with(
        "100",
        ["MLII", "V5"],
        "Patient 1",
    )


def test_create_patient_trims_request_fields_before_delegation(
    client: TestClient,
    patient_service: MagicMock,
):
    """Verify POST /patients passes trimmed values to PatientService.create_patient."""
    patient_id = uuid.uuid4()
    registered_at = datetime(2026, 12, 17, 15, 30, 0, tzinfo=timezone.utc)

    patient_service.create_patient.return_value = SimpleNamespace(
        patient_id=patient_id,
        label="Mario",
        dataset_source="mitdb",
        source_record="100",
        signals=[SimpleNamespace(channel_code="MLII")],
        ingestion_state=IngestionState.IDLE,
        registered_at=registered_at,
    )

    response = client.post(
        "/patients",
        json={"record": " 100 ", "signals": [" MLII "], "label": " Mario "},
    )

    assert response.status_code == status.HTTP_201_CREATED
    patient_service.create_patient.assert_called_once_with("100", ["MLII"], "Mario")


def test_create_patient_rejects_extra_fields(
    client: TestClient,
    patient_service: MagicMock,
):
    """Verify extra fields in POST /patients are rejected with 422."""
    response = client.post(
        "/patients",
        json={
            "record": "100",
            "signals": ["MLII"],
            "label": "Patient 1",
            "extra": "not_allowed",
        },
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    patient_service.create_patient.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {"record": "100", "signals": [], "label": "Mario"},
        {"record": "100", "signals": ["MLII", "MLII"], "label": "Mario"},
        {"record": "   ", "signals": ["MLII"], "label": "Mario"},
    ],
)
def test_create_patient_rejects_invalid_payload(
    client: TestClient,
    patient_service: MagicMock,
    payload: dict[str, object],
):
    """Verify invalid request bodies are rejected with 422 before calling service."""
    response = client.post("/patients", json=payload)

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    patient_service.create_patient.assert_not_called()


def test_create_patient_propagates_service_error(
    patient_service: MagicMock,
):
    """Verify exceptions raised by PatientService bubble up from the route."""
    patient_service.create_patient.side_effect = RuntimeError("service failure")
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_patient_service] = lambda: patient_service
    strict_client = TestClient(app, raise_server_exceptions=True)

    with pytest.raises(RuntimeError, match="service failure"):
        strict_client.post(
            "/patients",
            json={"record": "100", "signals": ["MLII"], "label": "Mario"},
        )

# endregion

# region Listing Routes Tests

def test_list_patients_returns_empty_list(
    client: TestClient,
    patient_service: MagicMock,
):
    """Verify GET /patients returns 200 and an empty list when no patients exist."""
    patient_service.list_patients.return_value = []

    response = client.get("/patients")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []
    patient_service.list_patients.assert_called_once_with()


def test_list_patients_returns_200_and_patients(
    client: TestClient,
    patient_service: MagicMock,
):
    """Verify GET /patients returns 200 and all serialized patients."""
    p1_id, p2_id = uuid.uuid4(), uuid.uuid4()
    t1 = datetime(2026, 12, 17, 15, 30, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 15, 35, 0, tzinfo=timezone.utc)

    patient_service.list_patients.return_value = [
        SimpleNamespace(
            patient_id=p1_id,
            label="Patient 1",
            dataset_source="MIT-BIH Arrhythmia",
            source_record="100",
            signals=[SimpleNamespace(channel_code="MLII")],
            ingestion_state=IngestionState.IDLE,
            registered_at=t1,
        ),
        SimpleNamespace(
            patient_id=p2_id,
            label="Patient 2",
            dataset_source="MIT-BIH Arrhythmia",
            source_record="100",
            signals=[SimpleNamespace(channel_code="V5")],
            ingestion_state=IngestionState.IDLE,
            registered_at=t2,
        ),
    ]

    response = client.get("/patients")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == [
        {
            "patient_id": str(p1_id),
            "label": "Patient 1",
            "dataset_source": "MIT-BIH Arrhythmia",
            "source_record": "100",
            "signals": ["MLII"],
            "ingestion_state": IngestionState.IDLE.value,
            "registered_at": "2026-12-17T15:30:00Z",
        },
        {
            "patient_id": str(p2_id),
            "label": "Patient 2",
            "dataset_source": "MIT-BIH Arrhythmia",
            "source_record": "100",
            "signals": ["V5"],
            "ingestion_state": IngestionState.IDLE.value,
            "registered_at": "2026-12-17T15:35:00Z",
        },
    ]
    patient_service.list_patients.assert_called_once_with()


# endregion
