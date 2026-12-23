"""BUSINESS LAYER (PATIENT SERVICE)
    Description: Patient use cases of the Ingestion-Service microservice.
    Responsibility: Validates a patient creation request against the catalog repository, persists the new patient in IDLE state, and lists registered patients.
    Independence: Depends on business models, business DTO mappers, data models/repositories, SQLAlchemy session boundary, and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Sequence

# Third-party
from sqlalchemy.orm import Session

# Business layer
from business.dto.catalog_dto import to_domain_record
from business.models.dataset import DatasetRecord

# Data layer
from data.models import Patient, PatientSignal
from data.repositories import CatalogRepository, PatientRepository

# Application exceptions
from exceptions import (
    DataLayerError,
    DatasetRecordNotFoundError,
    DuplicatePatientError,
    InvalidSignalSelectionError,
)

# endregion

# region Patient Service


class PatientService:
    """Create and manage patients."""

    def __init__(
        self,
        repository: PatientRepository,
        catalog_repository: CatalogRepository,
        session: Session,
    ) -> None:
        """Initialize the service.

        Args:
            repository: Repository used to persist and query patients.
            catalog_repository: Repository used to look up supported catalog records.
            session: Same SQLAlchemy session injected into the repositories,
                used here to commit or roll back the transaction.
        """
        self._repository = repository
        self._catalog_repository = catalog_repository
        self._session = session


    # region Patient Creation

    def create_patient(self, record: str, signals: Sequence[str], label: str) -> Patient:
        """Create a patient in IDLE state from a catalog record.

        The client is not trusted: label, record, and signals are validated
        before persistence, and label uniqueness is enforced by the database.

        Args:
            record: Catalog record identifier.
            signals: Channel codes to use, at least one and without duplicates.
            label: Patient label (surrounding spaces are removed).

        Returns:
            The persisted patient.

        Raises:
            DatasetRecordNotFoundError: If the record is not in the catalog.
            DatasetUnreadableError: If the record file cannot be read.
            InvalidSignalSelectionError: If the label is blank or the signal
                selection is empty, has duplicates, or contains unknown channels.
            DuplicatePatientError: If the label is already used.
            DataLayerError: If a database error occurs during persistence.
        """
        cleaned_label = label.strip()
        if not cleaned_label:
            raise InvalidSignalSelectionError("Patient label cannot be empty")

        catalog_row = self._catalog_repository.get_by_record_id(record)
        if catalog_row is None:
            raise DatasetRecordNotFoundError(f"Record {record} is not in the catalog")

        dataset_record = to_domain_record(catalog_row)
        self._validate_signals(dataset_record, signals)

        patient = Patient(
            label=cleaned_label,
            dataset_source=dataset_record.dataset_source,
            source_record=dataset_record.record,
            signals=[PatientSignal(channel_code=code) for code in signals],
        )

        self._repository.add(patient)
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return patient

    # endregion

    # region Patient Listing

    def list_patients(self) -> list[Patient]:
        """List all registered patients in deterministic order.

        Returns:
            List of all persisted Patient instances.
        """
        return self._repository.list_all()

    # endregion

    # region Helpers methods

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

    # endregion

# endregion