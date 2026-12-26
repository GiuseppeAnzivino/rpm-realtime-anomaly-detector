"""TEST SUITE (UNIT TESTS)
    Description: Tests of the patient service.
    Responsibility: Verifies the creation of a patient, patient listing, validation against the
    catalog repository, commit/rollback boundaries, and propagation of domain/persistence errors.
    Independence: In-memory SQLite database with CatalogRepository seeded in test fixtures.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third-party
import pytest
from sqlalchemy.exc import SQLAlchemyError

# Business layer
from business.services.patient_service import PatientService

# Data layer
from data.models import Patient
from data.repositories import CatalogRepository

# Application exceptions
from exceptions import (
    DataLayerError,
    DatasetRecordNotFoundError,
    DuplicatePatientError,
    InvalidSignalSelectionError,
)

# endregion

# region Fixtures


@pytest.fixture(name="catalog_repository")
def fixture_catalog_repository(session) -> CatalogRepository:
    """Provide a CatalogRepository seeded with a sample MIT-BIH catalog record."""
    repository = CatalogRepository(session)
    repository.upsert_many(
        [
            {
                "dataset_code": "mitdb",
                "dataset_name": "MIT-BIH Arrhythmia",
                "record_id": "100",
                "title": "MIT-BIH Arrhythmia record 100",
                "description": "PhysioNet MIT-BIH Arrhythmia recording (100).",
                "sample_rate_hz": 360.0,
                "sample_count": 650000,
                "annotations": "atr",
                "signals": [
                    {"code": "MLII", "unit": "mV"},
                    {"code": "V5", "unit": "mV"},
                ],
            }
        ]
    )
    session.flush()
    return repository


@pytest.fixture(name="service")
def fixture_service(patient_repository, catalog_repository, session):
    """Provide a patient service backed by the test database, session, and catalog repository."""
    return PatientService(patient_repository, catalog_repository, session)


# endregion

# region Creation Tests


def test_create_patient_persists_in_idle_state(service, session):
    """Verify that a valid request persists an IDLE patient with its signals."""
    patient = service.create_patient("100", ["MLII", "V5"], "Patient 1")

    stored = session.get(Patient, patient.patient_id)
    assert stored is not None
    assert stored.ingestion_state.value == "IDLE"
    assert [signal.channel_code for signal in stored.signals] == ["MLII", "V5"]


def test_create_patient_takes_the_source_from_the_catalog(service):
    """Verify that dataset_source comes from the catalog and source_record from the request."""
    patient = service.create_patient("100", ["MLII"], "Patient 1")

    assert patient.dataset_source == "MIT-BIH Arrhythmia"
    assert patient.source_record == "100"


def test_create_patient_strips_the_label(service):
    """Verify that the surrounding spaces are removed from the label."""
    patient = service.create_patient("100", ["MLII"], "  Patient 1  ")

    assert patient.label == "Patient 1"


def test_two_patients_can_share_record_and_signals(service):
    """Verify that two patients with different labels can use the same record and signals."""
    first = service.create_patient("100", ["MLII", "V5"], "Patient 1")
    second = service.create_patient("100", ["MLII", "V5"], "Patient 2")

    assert first.patient_id != second.patient_id


# endregion

# region Listing Tests


def test_list_patients_returns_empty_list_when_none_exist(service):
    """Verify that listing patients with no persisted records returns an empty list."""
    assert service.list_patients() == []


def test_list_patients_returns_all_registered_patients_in_order(service):
    """Verify that listing patients returns all persisted patients deterministically."""
    first = service.create_patient("100", ["MLII"], "Patient 1")
    second = service.create_patient("100", ["V5"], "Patient 2")

    patients = service.list_patients()

    assert [patient.patient_id for patient in patients] == [first.patient_id, second.patient_id]


# endregion

# region Catalog Error Tests


def test_create_patient_unknown_record(service, session):
    """Verify that an unknown record raises DatasetRecordNotFoundError and nothing is persisted."""
    with pytest.raises(DatasetRecordNotFoundError):
        service.create_patient("999", ["MLII"], "Patient 1")

    assert session.query(Patient).count() == 0


# endregion

# region Signal & Label Validation Tests


def test_create_patient_signal_not_in_record(service, session):
    """Verify that a signal absent from the record is rejected and nothing is persisted."""
    with pytest.raises(InvalidSignalSelectionError):
        service.create_patient("100", ["MLII", "ECG"], "Patient 1")

    assert session.query(Patient).count() == 0


def test_create_patient_without_signals(service):
    """Verify that an empty selection is rejected."""
    with pytest.raises(InvalidSignalSelectionError):
        service.create_patient("100", [], "Patient 1")


def test_create_patient_duplicate_signals(service):
    """Verify that a selection with repeated signals is rejected."""
    with pytest.raises(InvalidSignalSelectionError):
        service.create_patient("100", ["MLII", "MLII"], "Patient 1")


@pytest.mark.parametrize("blank_label", ["", "   ", "\t\n"])
def test_create_patient_blank_label_raises_invalid_signal_selection(service, blank_label):
    """Verify that an empty or whitespace-only label is rejected."""
    with pytest.raises(InvalidSignalSelectionError):
        service.create_patient("100", ["MLII"], blank_label)


# endregion

# region Label & Transaction Tests


def test_create_patient_duplicate_label(service):
    """Verify that a label already used, ignoring case and spaces, raises DuplicatePatientError."""
    service.create_patient("100", ["MLII"], "Patient 1")

    with pytest.raises(DuplicatePatientError):
        service.create_patient("100", ["V5"], " patient 1 ")


def test_create_patient_rolls_back_on_commit_failure(service, session, monkeypatch):
    """Verify that a failed commit rolls back the session and propagates the error."""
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
        service.create_patient("100", ["MLII"], "Patient 1")

    assert rolled_back is True
    assert session.query(Patient).count() == 0


def test_create_patient_propagates_data_layer_error(
    patient_repository,
    catalog_repository,
    session,
    monkeypatch,
):
    """Verify that DataLayerError from the repository propagates without swallowing it."""
    def test_failing_add(_patient):
        raise DataLayerError("boom")

    monkeypatch.setattr(patient_repository, "add", test_failing_add)
    service = PatientService(patient_repository, catalog_repository, session)

    with pytest.raises(DataLayerError):
        service.create_patient("100", ["MLII"], "Patient 1")


# endregion