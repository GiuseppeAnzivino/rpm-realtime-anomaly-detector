"""BUSINESS LAYER (PATIENT SERVICE)
    Description: Patient use cases of the Ingestion-Service microservice.
    Responsibility: Validates a patient creation request against the dataset catalog, persists the new patient in IDLE state, and lists registered patients.
    Independence: Depends only on the catalog interface, the patient repository and the application exceptions.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from collections.abc import Sequence

# Business layer
from business.models.dataset import DatasetRecord
from business.services.dataset_catalog import DatasetCatalog

# Data layer
from data.models import Patient, PatientSignal
from data.repositories import PatientRepository

# Application exceptions
from exceptions import InvalidSignalSelectionError

#endregion

#region Patient Service

class PatientService:
    """Create and manage patients."""

    def __init__(self, repository: PatientRepository, catalog: DatasetCatalog) -> None:
        """Initialize the service.

        Args:
            repository: Repository used to persist and query patients.
            catalog: Catalog of the supported dataset records.
        """
        self._repository = repository
        self._catalog = catalog

    def create_patient(self, record: str, signals: Sequence[str], label: str) -> Patient:
        """Create a patient in IDLE state from a catalog record.

        The client is not trusted: record and signals are checked against the
        catalog, and the uniqueness of the label is enforced by the database.

        Args:
            record: Catalog record identifier.
            signals: Channel codes to use, at least one and without duplicates.
            label: Patient label (surrounding spaces are removed).

        Returns:
            The persisted patient.

        Raises:
            DatasetRecordNotFoundError: If the record is not in the catalog.
            DatasetUnreadableError: If the record file cannot be read.
            InvalidSignalSelectionError: If the selection is empty, has duplicates
                or contains signals absent from the record.
            DuplicatePatientError: If the label is already used.
        """
        dataset_record = self._catalog.get_record(record)
        self._validate_signals(dataset_record, signals)

        patient = Patient(
            label=label.strip(),
            dataset_source=dataset_record.dataset_source,
            source_record=dataset_record.record,
            signals=[PatientSignal(channel_code=code) for code in signals],
        )
        self._repository.add(patient)
        return patient

    def list_patients(self) -> list[Patient]:
        """List all registered patients in deterministic order.

        Returns:
            List of all persisted Patient instances.
        """
        return self._repository.list_all()

    @staticmethod
    def _validate_signals(dataset_record: DatasetRecord, signals: Sequence[str]) -> None:
        """Check that the selected signals are valid for the record.

        Args:
            dataset_record: Record the signals are selected from.
            signals: Selected channel codes.

        Raises:
            InvalidSignalSelectionError: If the selection is empty, duplicated
                or contains signals not present in the record.
        """
        if not signals:
            raise InvalidSignalSelectionError("At least one signal must be selected")
        if len(set(signals)) != len(signals):
            raise InvalidSignalSelectionError("Duplicate signals in the selection")
        unknown = sorted(set(signals) - dataset_record.signal_codes)
        if unknown:
            raise InvalidSignalSelectionError(
                f"Signals not present in record {dataset_record.record}: {', '.join(unknown)}"
            )

#endregion