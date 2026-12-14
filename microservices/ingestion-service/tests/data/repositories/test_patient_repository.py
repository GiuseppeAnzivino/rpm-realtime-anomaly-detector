"""TEST SUITE (UNIT TESTS)
    Description: Tests of the patient repository.
    Responsibility: Verifies that a patient is stored with its signals in one transaction, that a label already in use is reported as DuplicatePatientError (ignoring case) and that other violations are not masked.
    Independence: In-memory SQLite database, no external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid

# Third party
import pytest
from sqlalchemy.exc import IntegrityError

# Data layer
from data.enums import IngestionState
from data.models import Patient, PatientSignal

# Application exceptions
from exceptions import DuplicatePatientError

#endregion

#region Patient Creation Tests

def test_add_persists_the_patient_with_generated_fields(
    patient_repository, session, build_patient
):
    """Verify that the stored patient gets its identity, the IDLE state and the registration time."""
    stored = patient_repository.add(build_patient())

    assert isinstance(stored.patient_id, uuid.UUID)
    assert stored.ingestion_state is IngestionState.IDLE
    assert stored.registered_at is not None
    assert session.query(Patient).count() == 1


def test_add_returns_the_given_patient(patient_repository, build_patient):
    """Verify that the repository returns the very instance that was passed."""
    patient = build_patient()

    assert patient_repository.add(patient) is patient


def test_add_stores_the_signals_with_the_patient(patient_repository, session, build_patient):
    """Verify that the selected signals are stored together with the patient."""
    stored = patient_repository.add(build_patient(signals=("V1", "MLII")))

    assert [signal.channel_code for signal in stored.signals] == ["MLII", "V1"]
    assert session.query(PatientSignal).count() == 2


def test_add_allows_the_same_record_and_signals_for_different_patients(
    patient_repository, session, build_patient
):
    """Verify that no uniqueness is enforced on the record and the signals."""
    patient_repository.add(build_patient(label="Patient 1"))
    patient_repository.add(build_patient(label="Patient 2"))

    assert session.query(Patient).count() == 2

#endregion

#region Duplicate Label Tests

@pytest.mark.parametrize("second_label", ["Patient 1", "PATIENT 1", "patient 1"])
def test_add_rejects_a_duplicate_label_ignoring_case(
    patient_repository, session, build_patient, second_label
):
    """Verify that a label already in use is reported as DuplicatePatientError, whatever the capitalization."""
    patient_repository.add(build_patient(label="Patient 1"))

    with pytest.raises(DuplicatePatientError):
        patient_repository.add(build_patient(label=second_label))

    assert session.query(Patient).count() == 1


def test_failed_add_leaves_no_signals_behind(patient_repository, session, build_patient):
    """Verify that the signals of a rejected patient are not stored."""
    patient_repository.add(build_patient(label="Patient 1", signals=("MLII",)))

    with pytest.raises(DuplicatePatientError):
        patient_repository.add(build_patient(label="patient 1", signals=("V1", "V2")))

    assert session.query(PatientSignal).count() == 1


def test_duplicate_error_keeps_the_original_cause(patient_repository, build_patient):
    """Verify that the database error stays available as the cause of the business error."""
    patient_repository.add(build_patient(label="Patient 1"))

    with pytest.raises(DuplicatePatientError) as raised:
        patient_repository.add(build_patient(label="Patient 1"))

    assert isinstance(raised.value.__cause__, IntegrityError)


def test_repository_stays_usable_after_a_failed_add(patient_repository, session, build_patient):
    """Verify that the session is rolled back, so a later patient can still be stored."""
    patient_repository.add(build_patient(label="Patient 1"))
    with pytest.raises(DuplicatePatientError):
        patient_repository.add(build_patient(label="Patient 1"))

    patient_repository.add(build_patient(label="Patient 2"))

    assert session.query(Patient).count() == 2

#endregion

#region Other Violation Tests

def test_add_reraises_other_integrity_errors(patient_repository, session, build_patient):
    """Verify that a violation not related to the label is not reported as a duplicate."""
    with pytest.raises(IntegrityError):
        patient_repository.add(build_patient(label="Patient 1", dataset_source=None))

    assert session.query(Patient).count() == 0


def test_repository_stays_usable_after_another_integrity_error(
    patient_repository, session, build_patient
):
    """Verify that the session is rolled back also when the violation is not a duplicate label."""
    with pytest.raises(IntegrityError):
        patient_repository.add(build_patient(label="Patient 1", dataset_source=None))

    patient_repository.add(build_patient(label="Patient 1"))

    assert session.query(Patient).count() == 1

#endregion