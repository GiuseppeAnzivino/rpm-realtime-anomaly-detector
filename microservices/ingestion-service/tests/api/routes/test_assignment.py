"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for clinician-patient assignment routes.
    Responsibility: Verifies HTTP status codes, request/response payloads, and delegation
    to AssignmentService for assignment creation, removal, and listing endpoints.
    Independence: Overrides get_assignment_service; no database or external services required.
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
from api.dependencies import get_assignment_service
from api.routes.assignment import router

# Business layer
from business.services import AssignmentService

# endregion

# region Helpers


def fixture_iso_z(value: datetime) -> str:
    """Format a UTC datetime with trailing 'Z' to match Pydantic JSON output."""
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# endregion

# region Fixtures


@pytest.fixture(name="assignment_service")
def fixture_assignment_service() -> MagicMock:
    """Create a mocked AssignmentService."""
    return MagicMock(spec=AssignmentService)


@pytest.fixture(name="client")
def fixture_client(assignment_service: MagicMock) -> TestClient:
    """Create a FastAPI TestClient with overridden assignment service dependency."""
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_assignment_service] = lambda: assignment_service
    return TestClient(app)


# endregion

# region Route Tests


def test_assign_clinician_to_patient_returns_201_and_payload(
    client: TestClient,
    assignment_service: MagicMock,
):
    """Verify POST /assignments/patients/{patient_id} creates and returns an assignment."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    assigned_at = datetime(2026, 12, 17, 16, 0, 0, tzinfo=timezone.utc)

    assignment_service.assign_clinician.return_value = SimpleNamespace(
        patient_id=patient_id,
        clinician_id=clinician_id,
        assigned_at=assigned_at,
    )

    response = client.post(
        f"/assignments/patients/{patient_id}",
        json={"clinician_id": str(clinician_id)},
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == {
        "patient_id": str(patient_id),
        "clinician_id": str(clinician_id),
        "assigned_at": fixture_iso_z(assigned_at),
    }
    assignment_service.assign_clinician.assert_called_once_with(
        patient_id,
        clinician_id,
    )


def test_assign_clinician_rejects_extra_fields(
    client: TestClient,
    assignment_service: MagicMock,
):
    """Verify extra fields in the request body are rejected with 422."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()

    response = client.post(
        f"/assignments/patients/{patient_id}",
        json={"clinician_id": str(clinician_id), "extra": "not_allowed"},
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assignment_service.assign_clinician.assert_not_called()


def test_unassign_clinician_from_patient_returns_204(
    client: TestClient,
    assignment_service: MagicMock,
):
    """Verify DELETE /assignments/patients/{patient_id}/clinicians/{clinician_id} returns 204."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    assignment_service.unassign_clinician.return_value = True

    response = client.delete(
        f"/assignments/patients/{patient_id}/clinicians/{clinician_id}",
    )

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""
    assignment_service.unassign_clinician.assert_called_once_with(
        patient_id,
        clinician_id,
    )


def test_list_assignments_for_clinician_returns_200_and_list(
    client: TestClient,
    assignment_service: MagicMock,
):
    """Verify GET /assignments/clinicians/{clinician_id} returns serialized assignments."""
    clinician_id = uuid.uuid4()
    p1, p2 = uuid.uuid4(), uuid.uuid4()
    t1 = datetime(2026, 12, 17, 16, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 16, 10, 0, tzinfo=timezone.utc)

    assignment_service.list_assignments_for_clinician.return_value = [
        SimpleNamespace(patient_id=p1, clinician_id=clinician_id, assigned_at=t1),
        SimpleNamespace(patient_id=p2, clinician_id=clinician_id, assigned_at=t2),
    ]

    response = client.get(f"/assignments/clinicians/{clinician_id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "assignments": [
            {
                "patient_id": str(p1),
                "clinician_id": str(clinician_id),
                "assigned_at": fixture_iso_z(t1),
            },
            {
                "patient_id": str(p2),
                "clinician_id": str(clinician_id),
                "assigned_at": fixture_iso_z(t2),
            },
        ]
    }
    assignment_service.list_assignments_for_clinician.assert_called_once_with(
        clinician_id
    )


def test_list_assignments_for_patient_returns_200_and_list(
    client: TestClient,
    assignment_service: MagicMock,
):
    """Verify GET /assignments/patients/{patient_id} returns serialized assignments."""
    patient_id = uuid.uuid4()
    c1, c2 = uuid.uuid4(), uuid.uuid4()
    t1 = datetime(2026, 12, 17, 16, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 16, 10, 0, tzinfo=timezone.utc)

    assignment_service.list_assignments_for_patient.return_value = (
        SimpleNamespace(patient_id=patient_id, clinician_id=c1, assigned_at=t1),
        SimpleNamespace(patient_id=patient_id, clinician_id=c2, assigned_at=t2),
    )

    response = client.get(f"/assignments/patients/{patient_id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "assignments": [
            {
                "patient_id": str(patient_id),
                "clinician_id": str(c1),
                "assigned_at": fixture_iso_z(t1),
            },
            {
                "patient_id": str(patient_id),
                "clinician_id": str(c2),
                "assigned_at": fixture_iso_z(t2),
            },
        ]
    }
    assignment_service.list_assignments_for_patient.assert_called_once_with(
        patient_id
    )


def test_list_assignments_for_patient_returns_empty_list(
    client: TestClient,
    assignment_service: MagicMock,
):
    """Verify GET /assignments/patients/{patient_id} returns an empty assignments list."""
    patient_id = uuid.uuid4()
    assignment_service.list_assignments_for_patient.return_value = []

    response = client.get(f"/assignments/patients/{patient_id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"assignments": []}
    assignment_service.list_assignments_for_patient.assert_called_once_with(
        patient_id
    )


# endregion
