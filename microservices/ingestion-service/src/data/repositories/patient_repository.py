"""DATA LAYER (PATIENT REPOSITORY)
    Description: Persistence of the simulated patients of the Ingestion-Service.
    Responsibility: Stores, retrieves, and lists simulated patients using an injected SQLAlchemy session.
    Independence: Knows only the patient model and the data layer errors; it knows nothing about HTTP or the dataset.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Sequence
import uuid

# Third party
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Data layer
from data.models import Patient

# Application exceptions
from exceptions import DuplicatePatientError

# endregion

# region Patient Repository


class PatientRepository:
    """
        Reads and writes the patients stored in the Ingestion DB.

        The session is injected, so the caller decides which database is used.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository.

            Args:
                session: The SQLAlchemy session used for every operation.
        """
        self._session = session

    # region Patient Creation

    def add(self, patient: Patient) -> Patient:
        """
            Store a patient together with its signals.

            The patient and its signals are saved in a single commit, so a
            failure never leaves signals without a patient. Labels are
            unique ignoring case; the uniqueness is checked by the database,
            so two concurrent requests cannot both succeed.

            Args:
                patient: The patient to store, with its signals already attached.

            Returns:
                The persisted patient.

            Raises:
                DuplicatePatientError: If another patient already has this label.
                IntegrityError: For any other violated constraint.
        """
        label = patient.label
        self._session.add(patient)
        try:
            self._session.commit()
        except IntegrityError as error:
            self._session.rollback()
            if label is not None and self._label_exists(label):
                raise DuplicatePatientError(
                    f"A patient with label {label!r} already exists"
                ) from error
            raise
        return patient

    # endregion

    # region Patient Queries

    def get_by_id(self, patient_id: uuid.UUID) -> Patient | None:
        """
            Retrieve a single patient by primary key.

            Args:
                patient_id: Identifier of the simulated patient.

            Returns:
                The matching Patient, or None if not found.
        """
        statement = select(Patient).where(Patient.patient_id == patient_id)
        return self._session.scalar(statement)

    def list_all(self) -> list[Patient]:
        """
            List all registered patients ordered deterministically.

            Returns:
                List of all Patient records.
        """
        statement = select(Patient).order_by(Patient.registered_at.asc(), Patient.patient_id.asc())
        return list(self._session.scalars(statement).all())

    def list_by_ids(self, patient_ids: Sequence[uuid.UUID]) -> list[Patient]:
        """
            List patients matching the provided identifiers.

            Args:
                patient_ids: Sequence of patient UUIDs to fetch.

            Returns:
                List of matching Patient records.
        """
        if not patient_ids:
            return []
        statement = (
            select(Patient)
            .where(Patient.patient_id.in_(patient_ids))
            .order_by(Patient.registered_at.asc(), Patient.patient_id.asc())
        )
        return list(self._session.scalars(statement).all())

    # endregion

    # region Internal Helpers

    def _label_exists(self, label: str) -> bool:
        """
            Tell whether a patient already has the label, ignoring case.

            It uses the same lower() as the unique index, so the answer
            always agrees with the constraint that rejected the insert.

            Args:
                label: The label to look for.

            Returns:
                True if a patient with this label exists.
        """
        statement = select(exists().where(func.lower(Patient.label) == func.lower(label)))
        return bool(self._session.scalar(statement))

    # endregion

# endregion