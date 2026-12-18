"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for PatientAssignmentRepository.
    Responsibility: Verifies assignment creation, duplicate/missing-patient integrity errors,
    unassignment, lookup/existence checks, and listing queries by clinician or patient.
    Independence: Uses an in-memory SQLite database with foreign keys enabled; no external services.
"""

from __future__ import annotations

# region Import

# Standard library
import uuid

# Third party
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

# Data layer
from data.enums import IngestionState
from data.models import Base, Patient, PatientAssignment
from data.repositories.patient_assignment_repository import PatientAssignmentRepository

# Exception
from exceptions import DuplicateAssignmentError

# endregion

# region Fixtures


@pytest.fixture(name="engine")
def fixture_engine():
    """Create an in-memory SQLite engine with foreign key constraints enforced."""
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    return engine


@pytest.fixture(name="session")
def fixture_session(engine):
    """Provide a SQLAlchemy session bound to the in-memory database."""
    SessionLocal = sessionmaker(bind=engine)
    db_session: Session = SessionLocal()
    try:
        yield db_session
    finally:
        db_session.close()


@pytest.fixture(name="repository")
def fixture_repository(session: Session) -> PatientAssignmentRepository:
    """Create a PatientAssignmentRepository instance for tests."""
    return PatientAssignmentRepository(session)


@pytest.fixture(name="build_patient")
def fixture_build_patient(session: Session):
    """Factory helper to persist a Patient record in the test database."""
    counter = 0

    def _build(
        *,
        label: str | None = None,
        dataset_source: str = "mitdb",
        source_record: str = "100",
        ingestion_state: IngestionState = IngestionState.IDLE,
    ) -> Patient:
        nonlocal counter
        counter += 1
        patient = Patient(
            label=label or f"Patient {counter}",
            dataset_source=dataset_source,
            source_record=source_record,
            ingestion_state=ingestion_state,
        )
        session.add(patient)
        session.commit()
        session.refresh(patient)
        return patient

    return _build


# endregion

# region Assignment & Unassignment Tests


def test_assign_persists_assignment_with_timestamp(
    repository: PatientAssignmentRepository,
    build_patient,
):
    """Verify that assigning a clinician creates a persisted PatientAssignment."""
    patient = build_patient(label="Mario Rossi")
    clinician_id = uuid.uuid4()

    assignment = repository.assign(patient.patient_id, clinician_id)

    assert assignment.patient_id == patient.patient_id
    assert assignment.clinician_id == clinician_id
    assert assignment.assigned_at is not None
    assert repository.exists(patient.patient_id, clinician_id) is True


def test_assign_duplicate_pair_raises_duplicate_assignment_error_and_leaves_session_usable(
    repository: PatientAssignmentRepository,
    build_patient,
):
    """Verify that assigning the same clinician twice to a patient raises DuplicateAssignmentError."""
    patient = build_patient(label="Luigi Verdi")
    clinician_id = uuid.uuid4()
    repository.assign(patient.patient_id, clinician_id)

    with pytest.raises(DuplicateAssignmentError):
        repository.assign(patient.patient_id, clinician_id)

    # Repository/session remains usable after rollback
    other_patient = build_patient(label="Anna Neri")
    second = repository.assign(other_patient.patient_id, clinician_id)
    assert second.patient_id == other_patient.patient_id


def test_assign_unknown_patient_raises_integrity_error(
    repository: PatientAssignmentRepository,
):
    """Verify that assigning a clinician to a non-existent patient fails on FK."""
    with pytest.raises(IntegrityError):
        repository.assign(uuid.uuid4(), uuid.uuid4())


def test_unassign_removes_existing_assignment_and_returns_true(
    repository: PatientAssignmentRepository,
    build_patient,
):
    """Verify that unassign deletes an existing assignment and returns True."""
    patient = build_patient()
    clinician_id = uuid.uuid4()
    repository.assign(patient.patient_id, clinician_id)

    deleted = repository.unassign(patient.patient_id, clinician_id)

    assert deleted is True
    assert repository.get(patient.patient_id, clinician_id) is None
    assert repository.exists(patient.patient_id, clinician_id) is False


def test_unassign_missing_assignment_returns_false(
    repository: PatientAssignmentRepository,
):
    """Verify that unassign returns False when no assignment exists."""
    assert repository.unassign(uuid.uuid4(), uuid.uuid4()) is False


# endregion

# region Query & Listing Tests


def test_list_by_clinician_and_list_patient_ids_by_clinician(
    repository: PatientAssignmentRepository,
    build_patient,
):
    """Verify listing assignments and patient IDs scoped to a single clinician."""
    clinician_a = uuid.uuid4()
    clinician_b = uuid.uuid4()

    patient_1 = build_patient(label="P1")
    patient_2 = build_patient(label="P2")
    patient_3 = build_patient(label="P3")

    repository.assign(patient_1.patient_id, clinician_a)
    repository.assign(patient_2.patient_id, clinician_a)
    repository.assign(patient_3.patient_id, clinician_b)

    assignments = repository.list_by_clinician(clinician_a)
    patient_ids = repository.list_patient_ids_by_clinician(clinician_a)

    assert len(assignments) == 2
    assert all(isinstance(item, PatientAssignment) for item in assignments)
    assert patient_ids == [patient_1.patient_id, patient_2.patient_id]


def test_list_by_patient_returns_all_assigned_clinicians(
    repository: PatientAssignmentRepository,
    build_patient,
):
    """Verify listing all assignments associated with a given patient."""
    patient = build_patient(label="Shared Patient")
    other_patient = build_patient(label="Other Patient")
    clinician_1 = uuid.uuid4()
    clinician_2 = uuid.uuid4()

    repository.assign(patient.patient_id, clinician_1)
    repository.assign(patient.patient_id, clinician_2)
    repository.assign(other_patient.patient_id, clinician_1)

    assignments = repository.list_by_patient(patient.patient_id)

    assert len(assignments) == 2
    assert {item.clinician_id for item in assignments} == {clinician_1, clinician_2}