"""TEST SUITE (UNIT TESTS)
    Description: Tests of the PatientSignal model and of its relation with Patient.
    Responsibility: Verifies the saving of the signals with the patient, the primary key, the foreign key, required columns and the removal of the signals with the patient.
    Independence: In-memory SQLite database, no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
import uuid

# Third party
import pytest
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError

# Data layer
from data.models import Patient, PatientSignal

#endregion

#region Persistence Tests

def test_signals_are_saved_with_the_patient(session, build_patient):
    """Verify that the signals added to a patient are stored in one commit."""
    patient = build_patient(signals=("V1", "MLII"))
    session.add(patient)
    session.commit()

    assert session.query(PatientSignal).count() == 2
    assert [signal.channel_code for signal in patient.signals] == ["MLII", "V1"]


def test_signal_points_back_to_its_patient(session, build_patient):
    """Verify that each signal can reach the patient that reproduces it."""
    patient = build_patient(signals=("MLII",))
    session.add(patient)
    session.commit()

    assert patient.signals[0].patient is patient
    assert patient.signals[0].patient_id == patient.patient_id


def test_a_patient_can_have_no_signals_at_model_level(session, build_patient):
    """Verify that the model does not force a signal; the rule belongs to the request validation."""
    session.add(build_patient(signals=()))
    session.commit()

    assert session.query(PatientSignal).count() == 0


def test_signal_channel_code_max_length(session, build_patient):
    """Verify that a channel code fitting String(20) is persisted without truncation."""
    channel = "CHANNEL_20_CHARS_MAX"[:20]
    patient = build_patient(signals=(channel,))
    session.add(patient)
    session.commit()
    session.expire_all()

    stored = session.execute(select(PatientSignal)).scalar_one()
    assert stored.channel_code == channel

#endregion

#region Key & Column Tests

def test_the_same_signal_can_belong_to_different_patients(session, build_patient):
    """Verify that two patients may reproduce the same channel."""
    session.add(build_patient(label="Patient 1", signals=("MLII",)))
    session.add(build_patient(label="Patient 2", signals=("MLII",)))
    session.commit()

    assert session.query(PatientSignal).count() == 2


def test_a_patient_cannot_have_the_same_signal_twice(session, build_patient):
    """Verify that the primary key rejects a repeated channel for the same patient."""
    patient = build_patient(signals=("MLII",))
    session.add(patient)
    session.commit()

    with pytest.raises(IntegrityError):
        session.execute(
            insert(PatientSignal).values(patient_id=patient.patient_id, channel_code="MLII")
        )


def test_signal_required_channel_code_is_enforced(session, build_patient):
    """Verify that a signal without channel_code is rejected by the database."""
    patient = build_patient(signals=())
    session.add(patient)
    session.commit()

    with pytest.raises(IntegrityError):
        session.execute(
            insert(PatientSignal).values(patient_id=patient.patient_id, channel_code=None)
        )

#endregion

#region Foreign Key Tests

def test_a_signal_needs_an_existing_patient(foreign_key_session):
    """Verify that a signal pointing to a nonexistent patient is rejected when foreign keys are enforced."""
    with pytest.raises(IntegrityError):
        foreign_key_session.execute(
            insert(PatientSignal).values(patient_id=uuid.uuid4(), channel_code="MLII")
        )


def test_deleting_a_patient_removes_its_signals(session, build_patient):
    """Verify that the session removes the signals together with the patient."""
    patient = build_patient()
    session.add(patient)
    session.commit()

    session.delete(patient)
    session.commit()

    assert session.query(PatientSignal).count() == 0


def test_database_cascade_removes_the_signals_of_a_deleted_patient(
    foreign_key_session, build_patient
):
    """Verify that the ON DELETE CASCADE of the database removes the signals, as in PostgreSQL."""
    patient = build_patient()
    foreign_key_session.add(patient)
    foreign_key_session.commit()

    foreign_key_session.execute(delete(Patient))
    foreign_key_session.commit()

    # Confirm child rows are removed at SQL level so no orphan records remain
    assert foreign_key_session.execute(select(PatientSignal)).first() is None

#endregion