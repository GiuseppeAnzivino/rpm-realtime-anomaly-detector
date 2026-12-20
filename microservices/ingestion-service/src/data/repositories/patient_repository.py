"""DATA LAYER (PATIENT REPOSITORY)
    Description: Persistence of the simulated patients of the Ingestion-Service.
    Responsibility: Stores, retrieves, and lists simulated patients using an injected SQLAlchemy session.
    Independence: Knows only the patient model and the data layer errors; it knows nothing about HTTP or the dataset.
"""

from __future__ import annotations

#region Import

# Standard library
from collections.abc import Sequence
import uuid

# Third party
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

# Data layer
from data.models import Patient

# Application exceptions
from exceptions import DataLayerError, DuplicatePatientError

#endregion

#region Patient Repository

class PatientRepository:
    """
        Reads and writes the patients stored in the Ingestion DB.

        The session is injected, so the caller controls transactions and
        database selection.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository.

            Args:
                session: The SQLAlchemy session used for every operation.
        """
        self._session = session

    #region Patient Creation

    def add(self, patient: Patient) -> Patient:
        """
            Store a patient together with its signals in the current transaction.

            Labels are unique ignoring case; uniqueness is enforced by the
            database index. The caller controls commit/rollback boundaries.

            Args:
                patient: The patient to store, with its signals already attached.

            Returns:
                The persisted patient.

            Raises:
                DuplicatePatientError: If another patient already has this label.
                DataLayerError: For any other database error or constraint violation.
        """
        self._session.add(patient)
        try:
            self._session.flush()
        except IntegrityError as exc:
            if _is_constraint_violation(exc, "uq_patients_label_lower"):
                raise DuplicatePatientError(
                    f"A patient with label {patient.label!r} already exists"
                ) from exc
            raise DataLayerError(
                f"Failed to persist patient {patient.label!r} due to integrity constraint."
            ) from exc
        except SQLAlchemyError as exc:
            raise DataLayerError("Database error while persisting patient.") from exc
        return patient

    #endregion

    #region Patient Queries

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

    #endregion

#endregion

#region Internal Helpers

def _is_constraint_violation(exc: IntegrityError, constraint_name: str) -> bool:
    orig_text = str(exc.orig or "").lower()
    return constraint_name.lower() in orig_text

#endregion