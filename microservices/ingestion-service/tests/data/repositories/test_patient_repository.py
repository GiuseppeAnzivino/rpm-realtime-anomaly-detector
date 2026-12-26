"""TEST SUITE (UNIT TESTS)
    Description: Tests of the patient repository.
    Responsibility: Verifies that a patient is stored with its signals in one transaction, that a label already in use is reported as DuplicatePatientError (ignoring case), that other violations are wrapped as DataLayerError, and that lookup and listing queries work as expected.
    Independence: In-memory SQLite database, no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timedelta, timezone
import uuid

# Third party
import pytest
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

# Data layer
from data.enums import IngestionState
from data.models import Patient, PatientSignal
from data.repositories import PatientRepository

# Application exceptions
from exceptions import DataLayerError, DuplicatePatientError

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

    assert {signal.channel_code for signal in stored.signals} == {"MLII", "V1"}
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
    session.commit()

    with pytest.raises(DuplicatePatientError):
        patient_repository.add(build_patient(label=second_label))

    session.rollback()
    assert session.query(Patient).count() == 1


def test_failed_add_leaves_no_signals_behind(patient_repository, session, build_patient):
    """Verify that the signals of a rejected patient are not stored."""
    patient_repository.add(build_patient(label="Patient 1", signals=("MLII",)))
    session.commit()

    with pytest.raises(DuplicatePatientError):
        patient_repository.add(build_patient(label="patient 1", signals=("V1", "V2")))

    session.rollback()
    assert session.query(PatientSignal).count() == 1


def test_duplicate_error_keeps_the_original_cause(
    patient_repository, session, build_patient
):
    """Verify that the database error stays available as the cause of the business error."""
    patient_repository.add(build_patient(label="Patient 1"))
    session.commit()

    with pytest.raises(DuplicatePatientError) as raised:
        patient_repository.add(build_patient(label="Patient 1"))

    session.rollback()
    assert isinstance(raised.value.__cause__, IntegrityError)


def test_repository_stays_usable_after_a_failed_add(
    patient_repository, session, build_patient
):
    """Verify that after caller rollback, a later patient can still be stored."""
    patient_repository.add(build_patient(label="Patient 1"))
    session.commit()

    with pytest.raises(DuplicatePatientError):
        patient_repository.add(build_patient(label="Patient 1"))

    session.rollback()
    patient_repository.add(build_patient(label="Patient 2"))
    session.commit()

    assert session.query(Patient).count() == 2

#endregion

#region Other Violation Tests

def test_add_wraps_other_integrity_errors_as_data_layer_error(
    patient_repository, session, build_patient
):
    """Verify that a violation not related to the label is wrapped as DataLayerError."""
    with pytest.raises(DataLayerError) as raised:
        patient_repository.add(build_patient(label="Patient 1", dataset_source=None))

    session.rollback()
    assert isinstance(raised.value.__cause__, IntegrityError)
    assert session.query(Patient).count() == 0


def test_add_with_none_label_raises_data_layer_error_not_duplicate(
    patient_repository, session, build_patient
):
    """Verify that a missing label does not trigger DuplicatePatientError."""
    with pytest.raises(DataLayerError) as raised:
        patient_repository.add(build_patient(label=None))

    session.rollback()
    assert not isinstance(raised.value, DuplicatePatientError)
    assert isinstance(raised.value.__cause__, IntegrityError)
    assert session.query(Patient).count() == 0


def test_add_wraps_sqlalchemy_error_as_data_layer_error(build_patient, monkeypatch):
    """Verify that generic SQLAlchemyError during flush is wrapped as DataLayerError."""
    from unittest.mock import MagicMock

    mock_session = MagicMock()
    db_error = SQLAlchemyError("flush failed")
    mock_session.flush.side_effect = db_error
    repo = PatientRepository(mock_session)

    with pytest.raises(DataLayerError) as raised:
        repo.add(build_patient(label="Patient 1"))

    assert raised.value.__cause__ is db_error


def test_repository_stays_usable_after_data_layer_error(
    patient_repository, session, build_patient
):
    """Verify that after caller rollback, a valid patient can still be stored."""
    with pytest.raises(DataLayerError):
        patient_repository.add(build_patient(label="Patient 1", dataset_source=None))

    session.rollback()
    patient_repository.add(build_patient(label="Patient 1"))
    session.commit()

    assert session.query(Patient).count() == 1

#endregion

#region Patient Query Tests

def test_get_by_id_returns_matching_patient_or_none(patient_repository, build_patient):
    """Verify that get_by_id returns the stored patient and None for unknown IDs."""
    stored = patient_repository.add(build_patient(label="Patient 1"))

    found = patient_repository.get_by_id(stored.patient_id)
    assert found is not None
    assert found.patient_id == stored.patient_id
    assert found.label == "Patient 1"

    assert patient_repository.get_by_id(uuid.uuid4()) is None


def test_list_all_returns_empty_list_when_no_patients_exist(patient_repository):
    """Verify that list_all returns an empty list when no patients are stored."""
    assert patient_repository.list_all() == []


def test_list_all_returns_all_patients_in_deterministic_order(
    patient_repository, build_patient
):
    """Verify that list_all returns all persisted patients in deterministic order."""
    first = patient_repository.add(build_patient(label="Patient 1"))
    second = patient_repository.add(build_patient(label="Patient 2"))
    third = patient_repository.add(build_patient(label="Patient 3"))

    patients = patient_repository.list_all()

    assert [patient.patient_id for patient in patients] == [
        first.patient_id,
        second.patient_id,
        third.patient_id,
    ]


def test_list_all_orders_by_registered_at_before_patient_id(
    patient_repository, session, build_patient
):
    """Verify deterministic ordering uses registered_at ascending first."""
    base_time = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    older = patient_repository.add(
        build_patient(label="Older", registered_at=base_time + timedelta(hours=2))
    )
    newer = patient_repository.add(
        build_patient(label="Newer", registered_at=base_time + timedelta(hours=1))
    )
    session.flush()

    ordered = patient_repository.list_all()

    assert [patient.patient_id for patient in ordered] == [
        newer.patient_id,
        older.patient_id,
    ]


def test_list_by_ids_returns_only_matching_patients(patient_repository, build_patient):
    """Verify that list_by_ids filters by requested IDs and ignores unknown ones."""
    first = patient_repository.add(build_patient(label="Patient 1"))
    patient_repository.add(build_patient(label="Patient 2"))
    third = patient_repository.add(build_patient(label="Patient 3"))

    patients = patient_repository.list_by_ids([third.patient_id, first.patient_id, uuid.uuid4()])

    assert [patient.patient_id for patient in patients] == [
        first.patient_id,
        third.patient_id,
    ]


def test_list_by_ids_returns_empty_list_for_empty_sequence(
    patient_repository, build_patient
):
    """Verify that list_by_ids returns [] when given an empty sequence."""
    patient_repository.add(build_patient(label="Patient 1"))

    assert patient_repository.list_by_ids([]) == []

#endregion