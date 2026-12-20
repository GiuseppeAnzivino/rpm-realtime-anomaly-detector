"""TEST SUITE (UNIT & INTEGRATION TESTS)
    Description: Unit and ORM mapping tests for the PatientAssignment model.
    Responsibility: Verifies table schema, composite primary key, foreign key constraints,
    defaults, cascade deletion, and relationship behavior with Patient.
    Independence: Uses an in-memory SQLite session with foreign keys enforced.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import datetime, timedelta

# Third party
import pytest
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, object_session

# Shared utilities
from time_utils import ensure_utc, utc_now

# Data layer
from data.enums import IngestionState
from data.models import Base, Patient, PatientAssignment

#endregion

#region Local Fixtures

@pytest.fixture(name="patient")
def fixture_patient(foreign_key_session: Session) -> Patient:
    """Create and persist a sample patient."""
    item = Patient(
        label="Mario Rossi",
        dataset_source="MIT-BIH Arrhythmia",
        source_record="100",
        ingestion_state=IngestionState.IDLE,
    )
    foreign_key_session.add(item)
    foreign_key_session.commit()
    foreign_key_session.refresh(item)
    return item

#endregion

#region Schema and Mapping Tests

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

#endregion

#region Persistence and Relationship Tests

def test_create_assignment_sets_assigned_at_default(
    foreign_key_session: Session,
    patient: Patient,
):
    """Ensure creating a PatientAssignment populates assigned_at automatically."""
    before = utc_now() - timedelta(seconds=1)
    clinician_id = uuid.uuid4()
    assignment = PatientAssignment(
        patient_id=patient.patient_id,
        clinician_id=clinician_id,
    )
    foreign_key_session.add(assignment)
    foreign_key_session.commit()
    foreign_key_session.refresh(assignment)
    after = utc_now() + timedelta(seconds=1)

    assert assignment.patient_id == patient.patient_id
    assert assignment.clinician_id == clinician_id
    assert assignment.patient is patient
    assert isinstance(assignment.assigned_at, datetime)
    assert before <= ensure_utc(assignment.assigned_at) <= after
    assert repr(assignment) == (
        f"PatientAssignment(patient_id={patient.patient_id!r}, "
        f"clinician_id={clinician_id!r})"
    )


def test_duplicate_patient_and_clinician_pair_raises_integrity_error(
    foreign_key_session: Session,
    patient: Patient,
):
    """Ensure the composite primary key prevents duplicate assignments."""
    clinician_id = uuid.uuid4()
    foreign_key_session.add(
        PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_id)
    )
    foreign_key_session.commit()

    # Open a second session bound to the same engine to test cross-session uniqueness
    bind = object_session(patient).get_bind()
    with Session(bind=bind) as other_session:
        other_session.add(
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_id)
        )
        with pytest.raises(IntegrityError):
            other_session.commit()
        other_session.rollback()


def test_multiple_clinicians_can_be_assigned_to_same_patient(
    foreign_key_session: Session,
    patient: Patient,
):
    """Ensure a patient can be linked to multiple clinicians."""
    clinician_a = uuid.uuid4()
    clinician_b = uuid.uuid4()

    foreign_key_session.add_all(
        [
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_a),
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_b),
        ]
    )
    foreign_key_session.commit()

    assigned_ids = {row.clinician_id for row in patient.assignments}
    assert assigned_ids == {clinician_a, clinician_b}


def test_same_clinician_can_be_assigned_to_multiple_patients(
    foreign_key_session: Session,
    patient: Patient,
):
    """Ensure the same clinician can manage more than one patient."""
    second_patient = Patient(
        label="Luigi Verdi",
        dataset_source="MIT-BIH Arrhythmia",
        source_record="101",
        ingestion_state=IngestionState.IDLE,
    )
    foreign_key_session.add(second_patient)
    foreign_key_session.commit()

    clinician_id = uuid.uuid4()
    foreign_key_session.add_all(
        [
            PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_id),
            PatientAssignment(patient_id=second_patient.patient_id, clinician_id=clinician_id),
        ]
    )
    foreign_key_session.commit()

    assert (
        foreign_key_session.query(PatientAssignment)
        .filter_by(clinician_id=clinician_id)
        .count()
        == 2
    )


def test_assignment_assigned_at_cannot_be_null(
    foreign_key_session: Session,
    patient: Patient,
):
    """Ensure assigned_at is enforced as NOT NULL at database level."""
    with pytest.raises(IntegrityError):
        foreign_key_session.execute(
            insert(PatientAssignment).values(
                patient_id=patient.patient_id,
                clinician_id=uuid.uuid4(),
                assigned_at=None,
            )
        )
    foreign_key_session.rollback()

#endregion

#region Foreign Key and Cascade Tests

def test_assignment_requires_existing_patient_when_fk_enabled(foreign_key_session: Session):
    """Ensure assigning a nonexistent patient fails when foreign keys are active."""
    with pytest.raises(IntegrityError):
        foreign_key_session.execute(
            insert(PatientAssignment).values(
                patient_id=uuid.uuid4(),
                clinician_id=uuid.uuid4(),
            )
        )
    foreign_key_session.rollback()


def test_deleting_patient_cascades_assignments_on_db(
    foreign_key_session: Session,
    patient: Patient,
):
    """Ensure ON DELETE CASCADE removes assignments when deleting via Core SQL."""
    foreign_key_session.add(
        PatientAssignment(patient_id=patient.patient_id, clinician_id=uuid.uuid4())
    )
    foreign_key_session.commit()

    # Use Core DELETE to exercise the database ON DELETE CASCADE constraint directly
    foreign_key_session.execute(
        delete(Patient).where(Patient.patient_id == patient.patient_id)
    )
    foreign_key_session.commit()

    assert foreign_key_session.execute(select(PatientAssignment)).first() is None

#endregion