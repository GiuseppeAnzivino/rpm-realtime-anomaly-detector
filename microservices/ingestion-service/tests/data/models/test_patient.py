"""TEST SUITE (UNIT TESTS)
    Description: Tests of the Patient model.
    Responsibility: Verifies the stored fields, the defaults, the required columns, the case-insensitive uniqueness of the label, relationships, cascades and the persistence of the ingestion parameters.
    Independence: In-memory SQLite database, no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import timedelta

# Third party
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

# Shared utilities
from time_utils import ensure_utc, utc_now

# Data layer
from data.enums import IngestionState
from data.models import Patient, PatientAssignment, PatientSignal

#endregion

#region Structure Tests

def test_patient_stores_explicit_fields():
    """Verify that the fields given at construction stay on the instance."""
    patient = Patient(label="Patient 1", dataset_source="mitdb", source_record="100")

    assert patient.label == "Patient 1"
    assert patient.dataset_source == "mitdb"
    assert patient.source_record == "100"


def test_patient_repr_shows_the_label_and_the_state():
    """Verify that the representation identifies the patient."""
    patient = Patient(label="Patient 1", ingestion_state=IngestionState.IDLE)

    assert "Patient 1" in repr(patient)
    assert "IDLE" in repr(patient)


def test_patient_repr_handles_missing_state():
    """Verify that the representation of a not yet saved patient does not fail."""
    assert "Patient 1" in repr(Patient(label="Patient 1"))

#endregion

#region Default Tests

def test_patient_defaults_are_applied_on_persist(session, build_patient):
    """Verify that identity, IDLE state, position and registration time are set on save."""
    patient = build_patient()
    session.add(patient)
    session.commit()

    assert isinstance(patient.patient_id, uuid.UUID)
    assert patient.ingestion_state is IngestionState.IDLE
    assert patient.position == 0
    assert patient.registered_at is not None


def test_patient_playback_parameters_are_empty_at_creation(session, build_patient):
    """Verify that sample rate, speed, batch size, loop and error are given only when the ingestion starts."""
    patient = build_patient()
    session.add(patient)
    session.commit()

    assert patient.sample_rate_hz is None
    assert patient.playback_speed is None
    assert patient.batch_size is None
    assert patient.loop_enabled is None
    assert patient.last_error is None


def test_patient_assignments_are_empty_at_creation_and_linked(session, build_patient):
    """Verify that a new patient starts with no assignments and links persisted ones."""
    patient = build_patient()
    session.add(patient)
    session.commit()

    assert patient.assignments == []

    clinician_id = uuid.uuid4()
    session.add(
        PatientAssignment(patient_id=patient.patient_id, clinician_id=clinician_id)
    )
    session.commit()
    session.expire_all()

    stored = session.get(Patient, patient.patient_id)
    assert [assignment.clinician_id for assignment in stored.assignments] == [clinician_id]


def test_patient_registered_at_is_generated_in_utc(session, build_patient):
    """Verify that the registration time is the current UTC time at save."""
    before = utc_now() - timedelta(seconds=1)
    patient = build_patient()
    session.add(patient)
    session.commit()
    after = utc_now() + timedelta(seconds=1)

    assert before <= ensure_utc(patient.registered_at) <= after


def test_patient_state_is_stored_as_enum_value(session, build_patient):
    """Verify with a raw query that the database holds the state string."""
    patient = build_patient(ingestion_state=IngestionState.RUNNING)
    session.add(patient)
    session.commit()

    stored = session.execute(text("SELECT ingestion_state FROM patients")).scalar_one()

    assert stored == "RUNNING"

#endregion

#region Required Column Tests

@pytest.mark.parametrize("column", ["label", "dataset_source", "source_record"])
def test_patient_required_columns_are_enforced(session, build_patient, column):
    """Verify that a patient without label, dataset source or record is rejected."""
    session.add(build_patient(**{column: None}))

    with pytest.raises(IntegrityError):
        session.commit()

#endregion

#region Label Uniqueness Tests

@pytest.mark.parametrize("second_label", ["Patient 1", "PATIENT 1", "patient 1"])
def test_patient_label_is_unique_ignoring_case(session, build_patient, second_label):
    """Verify that two patients cannot share a label, whatever the capitalization."""
    session.add(build_patient(label="Patient 1"))
    session.commit()
    session.add(build_patient(label=second_label))

    with pytest.raises(IntegrityError):
        session.commit()


def test_patients_can_share_record_and_signals(session, build_patient):
    """Verify that no uniqueness is enforced on the record and the signals."""
    session.add(build_patient(label="Patient 1"))
    session.add(build_patient(label="Patient 2"))
    session.commit()

    assert session.query(Patient).count() == 2

#endregion

#region Relationships & Cascades Tests

def test_patient_signals_ordered_by_channel_code(session, build_patient):
    """Verify that signals are loaded sorted by channel_code."""
    patient = build_patient(label="Patient 1", signals=("V5", "MLII"))
    session.add(patient)
    session.commit()
    session.expire_all()

    stored = session.get(Patient, patient.patient_id)
    assert [signal.channel_code for signal in stored.signals] == ["MLII", "V5"]


def test_patient_delete_cascades_signals_and_assignments(foreign_key_session, build_patient):
    """Verify that deleting a Patient removes related signals and assignments."""
    patient = build_patient(label="Patient 1", signals=("MLII",))
    patient.assignments = [PatientAssignment(clinician_id=uuid.uuid4())]

    foreign_key_session.add(patient)
    foreign_key_session.commit()

    foreign_key_session.delete(patient)
    foreign_key_session.commit()

    # Confirm child rows are removed so no orphan records remain
    assert foreign_key_session.query(PatientSignal).count() == 0
    assert foreign_key_session.query(PatientAssignment).count() == 0

#endregion

#region Ingestion Parameter Tests

def test_patient_ingestion_parameters_are_persisted(session, build_patient):
    """Verify that state, position, playback parameters and last error are saved and read back."""
    patient = build_patient(
        ingestion_state=IngestionState.FAILED,
        position=500,
        sample_rate_hz=360.0,
        playback_speed=2.0,
        batch_size=100,
        loop_enabled=True,
        last_error="record unreadable",
    )
    session.add(patient)
    session.commit()
    session.expire_all()

    stored = session.get(Patient, patient.patient_id)
    assert stored.ingestion_state is IngestionState.FAILED
    assert stored.position == 500
    assert stored.sample_rate_hz == 360.0
    assert stored.playback_speed == 2.0
    assert stored.batch_size == 100
    assert stored.loop_enabled is True
    assert stored.last_error == "record unreadable"

#endregion