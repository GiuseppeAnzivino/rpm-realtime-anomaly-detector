"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for clinician-patient assignment schemas.
    Responsibility: Verifies request validation (including forbidding extra fields and UUID parsing)
    and response serialization from domain assignment models.
    Independence: Pure unit tests with no database or network dependencies.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime, timezone
from types import SimpleNamespace
import uuid

# Third party
from pydantic import ValidationError
import pytest

# Api layer
from api.schemas.assignment import (
    AssignClinicianRequest,
    ClinicianAssignmentListResponse,
    PatientAssignmentResponse,
)

# endregion

# region Request Tests


def test_assign_clinician_request_accepts_valid_uuid():
    """Verify AssignClinicianRequest parses a valid UUID clinician_id."""
    clinician_id = uuid.uuid4()
    payload = AssignClinicianRequest(clinician_id=str(clinician_id))

    assert payload.clinician_id == clinician_id


def test_assign_clinician_request_rejects_invalid_uuid():
    """Verify AssignClinicianRequest rejects non-UUID clinician_id values."""
    with pytest.raises(ValidationError):
        AssignClinicianRequest(clinician_id="not-a-uuid")  # type: ignore[arg-type]


def test_assign_clinician_request_forbids_extra_fields():
    """Verify AssignClinicianRequest rejects unexpected fields."""
    with pytest.raises(ValidationError):
        AssignClinicianRequest(
            clinician_id=uuid.uuid4(),
            unexpected_field="value",
        )


# endregion

# region Response Tests


def test_patient_assignment_response_from_assignment():
    """Verify PatientAssignmentResponse serializes fields from an assignment object."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    assigned_at = datetime(2026, 12, 17, 15, 0, 0, tzinfo=timezone.utc)
    assignment = SimpleNamespace(
        patient_id=patient_id,
        clinician_id=clinician_id,
        assigned_at=assigned_at,
    )

    response = PatientAssignmentResponse.from_assignment(assignment)  # type: ignore[arg-type]

    assert response.patient_id == patient_id
    assert response.clinician_id == clinician_id
    assert response.assigned_at == assigned_at


def test_clinician_assignment_list_response_from_assignments():
    """Verify ClinicianAssignmentListResponse serializes multiple assignments."""
    clinician_id = uuid.uuid4()
    p1, p2 = uuid.uuid4(), uuid.uuid4()
    t1 = datetime(2026, 12, 17, 15, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 15, 5, 0, tzinfo=timezone.utc)
    assignments = [
        SimpleNamespace(patient_id=p1, clinician_id=clinician_id, assigned_at=t1),
        SimpleNamespace(patient_id=p2, clinician_id=clinician_id, assigned_at=t2),
    ]

    response = ClinicianAssignmentListResponse.from_assignments(assignments)  # type: ignore[arg-type]

    assert len(response.assignments) == 2
    assert response.assignments[0].patient_id == p1
    assert response.assignments[0].clinician_id == clinician_id
    assert response.assignments[0].assigned_at == t1
    assert response.assignments[1].patient_id == p2
    assert response.assignments[1].clinician_id == clinician_id
    assert response.assignments[1].assigned_at == t2


# endregion