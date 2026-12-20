"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for PatientAssignmentRepository.
    Responsibility: Verifies assignment creation, duplicate/missing-patient integrity errors,
    error wrapping, unassignment, lookup/existence checks, and listing queries by clinician or patient.
    Independence: Uses an in-memory SQLite database with foreign keys enabled; no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
from unittest.mock import MagicMock
import uuid

# Third party
import pytest
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

# Data layer
from data.models import PatientAssignment
from data.repositories import PatientAssignmentRepository, PatientRepository

# Exceptions
from exceptions import DataLayerError, DuplicateAssignmentError

#endregion

#region Assignment & Unassignment Tests

def test_assign_persists_assignment_with_timestamp(foreign_key_session, build_patient):
    """Verify that assigning a clinician creates a persisted PatientAssignment."""
    patient_repo = PatientRepository(foreign_key_session)
    patient = patient_repo.add(build_patient(label="Mario Rossi"))
    foreign_key_session.commit()

    clinician_id = uuid.uuid4()
    repository = PatientAssignmentRepository(foreign_key_session)

    assignment = repository.assign(patient.patient_id, clinician_id)

    assert assignment.patient_id == patient.patient_id
    assert assignment.clinician_id == clinician_id
    assert assignment.assigned_at is not None
    assert repository.exists(patient.patient_id, clinician_id) is True


def test_assign_duplicate_pair_raises_duplicate_assignment_error_and_leaves_session_usable(
    foreign_key_session, build_patient
):
    """Verify that assigning the same clinician twice raises DuplicateAssignmentError and keeps session usable."""
    patient_repo = PatientRepository(foreign_key_session)
    patient = patient_repo.add(build_patient(label="Luigi Verdi"))
    foreign_key_session.commit()

    clinician_id = uuid.uuid4()
    repository = PatientAssignmentRepository(foreign_key_session)
    repository.assign(patient.patient_id, clinician_id)
    foreign_key_session.commit()

    with pytest.raises(DuplicateAssignmentError):
        repository.assign(patient.patient_id, clinician_id)

    foreign_key_session.rollback()
    other_patient = patient_repo.add(build_patient(label="Anna Neri"))
    foreign_key_session.commit()
    second = repository.assign(other_patient.patient_id, clinician_id)
    assert second.patient_id == other_patient.patient_id


def test_assign_unknown_patient_raises_data_layer_error_with_fk_enabled(
    foreign_key_session,
):
    """Verify that assigning a clinician to a non-existent patient wraps FK IntegrityError."""
    repository = PatientAssignmentRepository(foreign_key_session)

    with pytest.raises(DataLayerError) as raised:
        repository.assign(uuid.uuid4(), uuid.uuid4())

    foreign_key_session.rollback()
    assert isinstance(raised.value.__cause__, IntegrityError)


def test_assign_wraps_sqlalchemy_error_as_data_layer_error(monkeypatch):
    """Verify that unexpected SQLAlchemy errors during flush raise DataLayerError."""
    mock_session = MagicMock()
    db_error = SQLAlchemyError("flush failed")
    mock_session.flush.side_effect = db_error
    repository = PatientAssignmentRepository(mock_session)

    with pytest.raises(DataLayerError) as raised:
        repository.assign(uuid.uuid4(), uuid.uuid4())

    assert raised.value.__cause__ is db_error


def test_unassign_removes_existing_assignment_and_returns_true(
    foreign_key_session, build_patient
):
    """Verify that unassign deletes an existing assignment and returns True."""
    patient_repo = PatientRepository(foreign_key_session)
    patient = patient_repo.add(build_patient(label="Elena Conti"))
    foreign_key_session.commit()

    clinician_id = uuid.uuid4()
    repository = PatientAssignmentRepository(foreign_key_session)
    repository.assign(patient.patient_id, clinician_id)
    foreign_key_session.commit()

    deleted = repository.unassign(patient.patient_id, clinician_id)

    assert deleted is True
    assert repository.get(patient.patient_id, clinician_id) is None
    assert repository.exists(patient.patient_id, clinician_id) is False


def test_unassign_missing_assignment_returns_false(foreign_key_session):
    """Verify that unassign returns False when no assignment exists."""
    repository = PatientAssignmentRepository(foreign_key_session)

    assert repository.unassign(uuid.uuid4(), uuid.uuid4()) is False


def test_unassign_wraps_sqlalchemy_error_as_data_layer_error():
    """Verify that database errors during unassign raise DataLayerError."""
    mock_session = MagicMock()
    db_error = SQLAlchemyError("delete failed")
    mock_session.execute.side_effect = db_error
    repository = PatientAssignmentRepository(mock_session)

    with pytest.raises(DataLayerError) as raised:
        repository.unassign(uuid.uuid4(), uuid.uuid4())

    assert raised.value.__cause__ is db_error

#endregion

#region Query & Listing Tests

def test_list_by_clinician_returns_assignments_scoped_to_clinician(
    foreign_key_session, build_patient
):
    """Verify listing assignments scoped to a single clinician in deterministic order."""
    patient_repo = PatientRepository(foreign_key_session)
    clinician_a = uuid.uuid4()
    clinician_b = uuid.uuid4()

    patient_1 = patient_repo.add(build_patient(label="P1"))
    patient_2 = patient_repo.add(build_patient(label="P2"))
    patient_3 = patient_repo.add(build_patient(label="P3"))
    foreign_key_session.commit()

    repository = PatientAssignmentRepository(foreign_key_session)
    repository.assign(patient_1.patient_id, clinician_a)
    repository.assign(patient_2.patient_id, clinician_a)
    repository.assign(patient_3.patient_id, clinician_b)

    assignments = repository.list_by_clinician(clinician_a)

    assert len(assignments) == 2
    assert all(isinstance(item, PatientAssignment) for item in assignments)
    assert [item.patient_id for item in assignments] == [
        patient_1.patient_id,
        patient_2.patient_id,
    ]


def test_list_by_patient_returns_all_assigned_clinicians(
    foreign_key_session, build_patient
):
    """Verify listing all assignments associated with a given patient."""
    patient_repo = PatientRepository(foreign_key_session)
    patient = patient_repo.add(build_patient(label="Shared Patient"))
    other_patient = patient_repo.add(build_patient(label="Other Patient"))
    foreign_key_session.commit()

    clinician_1 = uuid.uuid4()
    clinician_2 = uuid.uuid4()

    repository = PatientAssignmentRepository(foreign_key_session)
    repository.assign(patient.patient_id, clinician_1)
    repository.assign(patient.patient_id, clinician_2)
    repository.assign(other_patient.patient_id, clinician_1)

    assignments = repository.list_by_patient(patient.patient_id)

    assert len(assignments) == 2
    assert {item.clinician_id for item in assignments} == {clinician_1, clinician_2}

#endregion