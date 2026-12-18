"""DATA LAYER (PATIENT ASSIGNMENT REPOSITORY)
    Description: Persistence of clinician-to-patient assignments in the Ingestion-Service.
    Responsibility: Creates, queries, and removes patient_assignments rows using an injected SQLAlchemy session.
    Independence: Depends only on SQLAlchemy, the PatientAssignment model, and data/application errors.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Sequence
import uuid

# Third party
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Data layer
from data.models import PatientAssignment

# Exception
from exceptions import DuplicateAssignmentError

# endregion

# region Patient Assignment Repository


class PatientAssignmentRepository:
    """
        Reads and writes clinician assignments stored in Ingestion DB.

        The session is injected, so the caller controls transactions and
        database selection.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository.

            Args:
                session: The SQLAlchemy session used for database operations.
        """
        self._session = session

    # region Mutations

    def assign(self, patient_id: uuid.UUID, clinician_id: uuid.UUID) -> PatientAssignment:
        """
            Assign a clinician to a patient.

            Args:
                patient_id: Identifier of the simulated patient.
                clinician_id: Logical identifier of the clinician from Auth DB.

            Returns:
                The persisted PatientAssignment instance.

            Raises:
                DuplicateAssignmentError: If the clinician is already assigned to the patient.
                IntegrityError: If another database constraint is violated (e.g., patient does not exist).
        """
        if self.exists(patient_id, clinician_id):
            raise DuplicateAssignmentError(
                f"Patient {patient_id} is already assigned to clinician {clinician_id}."
            )

        assignment = PatientAssignment(
            patient_id=patient_id,
            clinician_id=clinician_id,
        )
        self._session.add(assignment)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            if self.exists(patient_id, clinician_id):
                raise DuplicateAssignmentError(
                    f"Patient {patient_id} is already assigned to clinician {clinician_id}."
                ) from exc
            raise
        self._session.refresh(assignment)
        return assignment

    def unassign(self, patient_id: uuid.UUID, clinician_id: uuid.UUID) -> bool:
        """
            Remove an assignment between a patient and a clinician.

            Args:
                patient_id: Identifier of the simulated patient.
                clinician_id: Logical identifier of the clinician.

            Returns:
                True if a row was deleted, False if no matching assignment existed.
        """
        statement = delete(PatientAssignment).where(
            PatientAssignment.patient_id == patient_id,
            PatientAssignment.clinician_id == clinician_id,
        )
        try:
            result = self._session.execute(statement)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return bool(result.rowcount)

    # endregion

    # region Queries

    def get(self, patient_id: uuid.UUID, clinician_id: uuid.UUID) -> PatientAssignment | None:
        """
            Fetch a specific assignment by composite primary key.

            Args:
                patient_id: Identifier of the simulated patient.
                clinician_id: Logical identifier of the clinician.

            Returns:
                The matching PatientAssignment, or None if not found.
        """
        statement = select(PatientAssignment).where(
            PatientAssignment.patient_id == patient_id,
            PatientAssignment.clinician_id == clinician_id,
        )
        return self._session.scalar(statement)

    def exists(self, patient_id: uuid.UUID, clinician_id: uuid.UUID) -> bool:
        """
            Check whether a clinician is already assigned to a patient.
        """
        return self.get(patient_id, clinician_id) is not None

    def list_by_clinician(self, clinician_id: uuid.UUID) -> Sequence[PatientAssignment]:
        """
            List all assignments for a given clinician, ordered by assigned_at.
        """
        statement = (
            select(PatientAssignment)
            .where(PatientAssignment.clinician_id == clinician_id)
            .order_by(PatientAssignment.assigned_at.asc(), PatientAssignment.patient_id.asc())
        )
        return list(self._session.scalars(statement).all())

    def list_patient_ids_by_clinician(self, clinician_id: uuid.UUID) -> list[uuid.UUID]:
        """
            Return only the patient IDs assigned to a clinician.
        """
        statement = (
            select(PatientAssignment.patient_id)
            .where(PatientAssignment.clinician_id == clinician_id)
            .order_by(PatientAssignment.assigned_at.asc(), PatientAssignment.patient_id.asc())
        )
        return list(self._session.scalars(statement).all())

    def list_by_patient(self, patient_id: uuid.UUID) -> Sequence[PatientAssignment]:
        """
            List all clinician assignments for a given patient.
        """
        statement = (
            select(PatientAssignment)
            .where(PatientAssignment.patient_id == patient_id)
            .order_by(PatientAssignment.assigned_at.asc(), PatientAssignment.clinician_id.asc())
        )
        return list(self._session.scalars(statement).all())

    # endregion

# endregion