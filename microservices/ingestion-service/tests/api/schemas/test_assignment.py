"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for clinician-patient assignment schemas.
    Responsibility: Verifies request validation (including forbidding extra fields and UUID parsing)
    and response serialization via Pydantic validation.
    Independence: Pure unit tests with no database or network dependencies.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime, timezone
from types import SimpleNamespace
import uuid

# Third party
import pytest
from pydantic import ValidationError

# Api layer
# Api layer
from api.schemas.assignment import (
    AssignClinicianRequest,
    ClinicianAssignmentListResponse,
    PatientAssignmentListResponse,
    PatientAssignmentResponse,
)

# endregion

# region Request Tests


def test_assign_clinician_request_accepts_uuid_string_and_instance():
    """Verify AssignClinicianRequest parses a valid UUID from both str and UUID."""
    clinician_id = uuid.uuid4()

    from_str = AssignClinicianRequest(clinician_id=str(clinician_id))
    from_uuid = AssignClinicianRequest(clinician_id=clinician_id)

    assert from_str.clinician_id == clinician_id
    assert from_uuid.clinician_id == clinician_id


@pytest.mark.parametrize("payload", [{}, {"clinician_id": "not-a-uuid"}, {"clinician_id": ""}])
def test_assign_clinician_request_rejects_invalid_uuid_or_missing(payload):
    """Verify AssignClinicianRequest rejects missing or non-UUID clinician_id values."""
    with pytest.raises(ValidationError):
        AssignClinicianRequest.model_validate(payload)


def test_assign_clinician_request_forbids_extra_fields():
    """Verify AssignClinicianRequest rejects unexpected fields."""
    with pytest.raises(ValidationError):
        AssignClinicianRequest(
            clinician_id=uuid.uuid4(),
            unexpected_field="value",
        )


# endregion

# region Response Tests


def test_patient_assignment_response_from_attributes_and_dict():
    """Verify PatientAssignmentResponse validates both attribute objects and dicts."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    assigned_at = datetime(2026, 12, 17, 15, 0, 0, tzinfo=timezone.utc)
    assignment = SimpleNamespace(
        patient_id=patient_id,
        clinician_id=clinician_id,
        assigned_at=assigned_at,
    )

    from_obj = PatientAssignmentResponse.model_validate(assignment)
    from_dict = PatientAssignmentResponse.model_validate(
        {
            "patient_id": str(patient_id),
            "clinician_id": clinician_id,
            "assigned_at": assigned_at.isoformat(),
        }
    )

    assert from_obj.patient_id == patient_id
    assert from_obj.clinician_id == clinician_id
    assert from_obj.assigned_at == assigned_at
    assert from_dict == from_obj


@pytest.mark.parametrize(
    "source",
    [
        SimpleNamespace(patient_id=uuid.uuid4(), clinician_id=uuid.uuid4()),
        {"patient_id": "bad-uuid", "clinician_id": str(uuid.uuid4()), "assigned_at": "2026-12-17T15:00:00Z"},
        {"patient_id": str(uuid.uuid4()), "clinician_id": str(uuid.uuid4()), "assigned_at": "not-a-date"},
    ],
)
def test_patient_assignment_response_rejects_invalid_fields(source):
    """Verify PatientAssignmentResponse rejects missing attributes or invalid types."""
    with pytest.raises(ValidationError):
        PatientAssignmentResponse.model_validate(source)


def test_clinician_assignment_list_response_from_attributes_and_empty():
    """Verify ClinicianAssignmentListResponse handles multiple items, dicts, and empty lists."""
    clinician_id = uuid.uuid4()
    p1, p2 = uuid.uuid4(), uuid.uuid4()
    t1 = datetime(2026, 12, 17, 15, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 15, 5, 0, tzinfo=timezone.utc)
    assignments = [
        SimpleNamespace(patient_id=p1, clinician_id=clinician_id, assigned_at=t1),
        SimpleNamespace(patient_id=p2, clinician_id=clinician_id, assigned_at=t2),
    ]

    response = ClinicianAssignmentListResponse.model_validate({"assignments": assignments})
    empty_response = ClinicianAssignmentListResponse.model_validate(
        SimpleNamespace(assignments=[])
    )

    assert len(response.assignments) == 2
    assert (response.assignments[0].patient_id, response.assignments[0].assigned_at) == (p1, t1)
    assert (response.assignments[1].patient_id, response.assignments[1].assigned_at) == (p2, t2)
    assert empty_response.assignments == []


def test_clinician_assignment_list_response_rejects_malformed_item():
    """Verify ClinicianAssignmentListResponse rejects assignment entries missing fields."""
    with pytest.raises(ValidationError):
        ClinicianAssignmentListResponse.model_validate(
            {"assignments": [SimpleNamespace(patient_id=uuid.uuid4())]}
        )

def test_patient_assignment_list_response_from_attributes_and_empty():
    """Verify PatientAssignmentListResponse handles multiple items, dicts, and empty lists."""
    patient_id = uuid.uuid4()
    c1, c2 = uuid.uuid4(), uuid.uuid4()
    t1 = datetime(2026, 12, 17, 15, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 15, 5, 0, tzinfo=timezone.utc)
    assignments = [
        SimpleNamespace(patient_id=patient_id, clinician_id=c1, assigned_at=t1),
        SimpleNamespace(patient_id=patient_id, clinician_id=c2, assigned_at=t2),
    ]

    response = PatientAssignmentListResponse.model_validate({"assignments": assignments})
    empty_response = PatientAssignmentListResponse.model_validate(
        SimpleNamespace(assignments=[])
    )

    assert len(response.assignments) == 2
    assert (response.assignments[0].clinician_id, response.assignments[0].assigned_at) == (c1, t1)
    assert (response.assignments[1].clinician_id, response.assignments[1].assigned_at) == (c2, t2)
    assert empty_response.assignments == []


def test_patient_assignment_list_response_rejects_malformed_item():
    """Verify PatientAssignmentListResponse rejects assignment entries missing fields."""
    with pytest.raises(ValidationError):
        PatientAssignmentListResponse.model_validate(
            {"assignments": [SimpleNamespace(clinician_id=uuid.uuid4())]}
        )


# endregion
