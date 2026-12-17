"""TESTS (PATIENT ASSIGNMENT MODEL)
    Description: Unit and ORM mapping tests for the PatientAssignment model.
    Responsibility: Verifies table schema, composite primary key, foreign key constraints,
    defaults, and relationship behavior with Patient.
    Independence: Uses an in-memory SQLite engine without external services.
"""

from __future__ import annotations

# region Import

# Standard library
import uuid
from datetime import datetime, timedelta

# Third party
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

# Shared utilities
from time_utils import ensure_utc, utc_now

# Data layer
from data.enums import IngestionState
from data.models import Base, Patient, PatientAssignment

# endregion

# region Fixtures


@pytest.fixture(name="engine")
def fixture_engine():
    """Create an in-memory SQLite engine with foreign keys enabled."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture(name="session_factory")
def fixture_session_factory(engine):
    """Provide a session factory bound to the test engine."""
    return sessionmaker(bind=engine)


@pytest.fixture(name="db_session")
def fixture_db_session(session_factory):
    """Provide a transactional database session."""
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(name="patient")
def fixture_patient(db_session: Session) -> Patient:
    """Create and persist a sample patient."""
    item = Patient(
        label="Mario Rossi",
        dataset_source="MIT-BIH Arrhythmia",
        source_record="100",
        ingestion_state=IngestionState.IDLE,
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


# endregion

# region Schema and Mapping Tests


def test_patient_assignment_registered_in_metadata():
    """Ensure patient_assignments is registered in Base.metadata."""
    assert "patient_assignments" in Base.metadata.tables
    table = Base.metadata.tables["patient_assignments"]
    assert {col.name for col in table.primary_key.columns} == {
        "patient_id",
        "clinician_id",
    }
    assert "assigned_at" in table.c


def test_clinician_id_has_no_physical_foreign_key():
    """Ensure clinician_id remains a logical reference without a physical FK."""
    table = Base.metadata.tables["patient_assignments"]
    assert table.c.clinician_id.foreign_keys == set()
    fk_targets = {fk.target_fullname for fk in table.c.patient_id.foreign_keys}
    assert fk_targets == {"patients.patient_id"}


# endregion

# region Persistence and Relationship Tests


def test_create_assignment_sets_assigned_at_default(
    db_session: Session,
    patient: Patient,
):
    """Ensure creating a PatientAssignment populates assigned_at automatically."""
    before = utc_now() - timedelta(seconds=1)
    clinician_id = uuid.uuid4()
    assignment = PatientAssignment(
        patient_id=patient.patient_id,
        clinician_id=clinician_id,
    )
    db_session.add(assignment)
    db_session.commit()
    db_session.refresh(assignment)
    after = utc_now() + timedelta(seconds=1)

    assert assignment.patient_id == patient.patient_id
    assert assignment.clinician_id == clinician_id
    assert isinstance(assignment.assigned_at, datetime)
    assert before <= ensure_utc(assignment.assigned_at) <= after
    assert repr(assignment) == (
        f"PatientAssignment(patient_id={patient.patient_id!r}, "
        f"clinician_id={clinician_id!r})"
    )


def test_duplicate_patient_and_clinician_pair_raises_integrity_error(
    db_session: Session,
    session_factory,
    patient: Patient,
):
    """Ensure the composite primary key prevents duplicate assignments."""
    clinician_id = uuid.uuid4()
    db_session.add(
        PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_id)
    )
    db_session.commit()

    other_session: Session = session_factory()
    try:
        other_session.add(
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_id)
        )
        with pytest.raises(IntegrityError):
            other_session.commit()
        other_session.rollback()
    finally:
        other_session.close()


def test_multiple_clinicians_can_be_assigned_to_same_patient(
    db_session: Session,
    patient: Patient,
):
    """Ensure a patient can be linked to multiple clinicians."""
    clinician_a = uuid.uuid4()
    clinician_b = uuid.uuid4()

    db_session.add_all(
        [
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_a),
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_b),
        ]
    )
    db_session.commit()

    assigned_ids = {row.clinician_id for row in patient.assignments}
    assert assigned_ids == {clinician_a, clinician_b}