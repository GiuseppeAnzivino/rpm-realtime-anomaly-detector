"""TEST SUITE (UNIT & TRANSACTION TESTS)
    Description: Tests for AssignmentService.
    Responsibility: Verifies clinician assignment, missing-patient and duplicate error handling,
    commit/rollback boundaries, unassignment, and listing assignments for a clinician or patient.
    Independence: Uses shared SQLite fixtures for persistence flows and monkeypatch for failure boundaries.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import uuid

# Third-party
import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# Business layer
from business.services.assignment_service import AssignmentService

# Data layer
from data.repositories import PatientAssignmentRepository, PatientRepository

# Application exceptions
from exceptions import DataLayerError, DuplicateAssignmentError, PatientNotFoundError

# endregion

# region Fixtures


@pytest.fixture(name="service")
def fixture_service(
    patient_assignment_repository: PatientAssignmentRepository,
    patient_repository: PatientRepository,
    session: Session,
) -> AssignmentService:
    """Provide an AssignmentService wired to shared repository and session fixtures."""
    return AssignmentService(
        assignment_repository=patient_assignment_repository,
        patient_repository=patient_repository,
        session=session,
    )


# endregion

# region Assignment Tests


def test_assign_clinician_creates_assignment_when_patient_exists(
    service: AssignmentService,
    sample_patient_id: uuid.UUID,
):
    """Verify assign_clinician persists and returns the assignment on valid input."""
    clinician_id = uuid.uuid4()

    assignment = service.assign_clinician(sample_patient_id, clinician_id)

    assert assignment.patient_id == sample_patient_id
    assert assignment.clinician_id == clinician_id


def test_assign_clinician_raises_patient_not_found_when_patient_missing(
    service: AssignmentService,
):
    """Verify assign_clinician raises PatientNotFoundError when patient does not exist."""
    clinician_id = uuid.uuid4()

    with pytest.raises(PatientNotFoundError):
        service.assign_clinician(uuid.uuid4(), clinician_id)


def test_assign_clinician_raises_duplicate_assignment_error(
    service: AssignmentService,
    sample_patient_id: uuid.UUID,
):
    """Verify assign_clinician raises DuplicateAssignmentError on duplicate link."""
    clinician_id = uuid.uuid4()
    service.assign_clinician(sample_patient_id, clinician_id)

    with pytest.raises(DuplicateAssignmentError):
        service.assign_clinician(sample_patient_id, clinician_id)


def test_unassign_clinician_removes_existing_and_returns_false_when_absent(
    service: AssignmentService,
    sample_patient_id: uuid.UUID,
):
    """Verify unassign_clinician deletes an existing assignment and reports missing ones."""
    clinician_id = uuid.uuid4()
    service.assign_clinician(sample_patient_id, clinician_id)

    assert service.unassign_clinician(sample_patient_id, clinician_id) is True
    assert service.unassign_clinician(sample_patient_id, clinician_id) is False


# endregion

# region Listing Tests


def test_list_assignments_for_clinician_returns_assignments(
    service: AssignmentService,
    sample_patient_id: uuid.UUID,
):
    """Verify list_assignments_for_clinician returns persisted assignments."""
    clinician_id = uuid.uuid4()
    service.assign_clinician(sample_patient_id, clinician_id)

    items = list(service.list_assignments_for_clinician(clinician_id))

    assert len(items) == 1
    assert items[0].patient_id == sample_patient_id
    assert items[0].clinician_id == clinician_id


def test_list_assignments_for_patient_returns_assignments(
    service: AssignmentService,
    sample_patient_id: uuid.UUID,
):
    """Verify list_assignments_for_patient returns all persisted assignments for the patient."""
    clinician_a = uuid.uuid4()
    clinician_b = uuid.uuid4()
    service.assign_clinician(sample_patient_id, clinician_a)
    service.assign_clinician(sample_patient_id, clinician_b)

    items = list(service.list_assignments_for_patient(sample_patient_id))

    assert len(items) == 2
    assert {item.patient_id for item in items} == {sample_patient_id}
    assert {item.clinician_id for item in items} == {clinician_a, clinician_b}


def test_list_assignments_for_patient_returns_empty_sequence_when_none(
    service: AssignmentService,
):
    """Verify list_assignments_for_patient returns an empty sequence for unknown/unassigned patients."""
    items = list(service.list_assignments_for_patient(uuid.uuid4()))

    assert items == []


# endregion

# region Transaction Boundary Tests


def test_assign_clinician_rolls_back_when_commit_fails(
    service: AssignmentService,
    session: Session,
    sample_patient_id: uuid.UUID,
    monkeypatch,
):
    """Verify assign_clinician rolls back and re-raises when commit fails."""
    rolled_back = False
    original_rollback = session.rollback

    def test_failing_commit():
        raise SQLAlchemyError("commit failed")

    def test_rollback():
        nonlocal rolled_back
        rolled_back = True
        original_rollback()

    monkeypatch.setattr(session, "commit", test_failing_commit)
    monkeypatch.setattr(session, "rollback", test_rollback)

    with pytest.raises(SQLAlchemyError):
        service.assign_clinician(sample_patient_id, uuid.uuid4())

    assert rolled_back is True


def test_assign_clinician_propagates_data_layer_error(
    service: AssignmentService,
    patient_assignment_repository: PatientAssignmentRepository,
    session: Session,
    sample_patient_id: uuid.UUID,
    monkeypatch,
):
    """Verify assign_clinician propagates DataLayerError without committing."""
    committed = False

    def test_failing_assign(_patient_id, _clinician_id):
        raise DataLayerError("boom")

    def test_commit():
        nonlocal committed
        committed = True

    monkeypatch.setattr(patient_assignment_repository, "assign", test_failing_assign)
    monkeypatch.setattr(session, "commit", test_commit)

    with pytest.raises(DataLayerError):
        service.assign_clinician(sample_patient_id, uuid.uuid4())

    assert committed is False


def test_unassign_clinician_rolls_back_when_commit_fails(
    service: AssignmentService,
    session: Session,
    sample_patient_id: uuid.UUID,
    monkeypatch,
):
    """Verify unassign_clinician rolls back and re-raises when commit fails."""
    clinician_id = uuid.uuid4()
    service.assign_clinician(sample_patient_id, clinician_id)

    rolled_back = False
    original_rollback = session.rollback

    def test_failing_commit():
        raise SQLAlchemyError("commit failed")

    def test_rollback():
        nonlocal rolled_back
        rolled_back = True
        original_rollback()

    monkeypatch.setattr(session, "commit", test_failing_commit)
    monkeypatch.setattr(session, "rollback", test_rollback)

    with pytest.raises(SQLAlchemyError):
        service.unassign_clinician(sample_patient_id, clinician_id)

    assert rolled_back is True


# endregion
