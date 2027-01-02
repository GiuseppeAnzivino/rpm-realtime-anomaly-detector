"""BUSINESS LAYER (ASSIGNMENT SERVICE)
    Description: Clinician assignment use cases of the Ingestion-Service microservice.
    Responsibility: Validates patient existence and assignment rules before delegating persistence and queries to repositories.
    Independence: Depends on data repositories, domain models, SQLAlchemy session boundary, and application exceptions; knows nothing about HTTP.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Sequence
import uuid

# Third-party
from sqlalchemy.orm import Session

# Data layer
from data.models import PatientAssignment
from data.repositories import PatientAssignmentRepository, PatientRepository

# Application exceptions
from exceptions import DataLayerError, DuplicateAssignmentError, PatientNotFoundError

# endregion

# region Assignment Service


class AssignmentService:
    """Manage clinician-to-patient assignments."""

    def __init__(
        self,
        assignment_repository: PatientAssignmentRepository,
        patient_repository: PatientRepository,
        session: Session,
    ) -> None:
        """Initialize the service.

        Args:
            assignment_repository: Repository managing patient-clinician links.
            patient_repository: Repository used to verify and retrieve patients.
            session: Same SQLAlchemy session injected into the repositories,
                used here to commit or roll back write transactions.
        """
        self._assignment_repository = assignment_repository
        self._patient_repository = patient_repository
        self._session = session

    # region Patient Assignment

    def assign_clinician(
        self,
        patient_id: uuid.UUID,
        clinician_id: uuid.UUID,
    ) -> PatientAssignment:
        """Assign a clinician to an existing patient.

        Args:
            patient_id: Identifier of the patient to assign.
            clinician_id: Logical identifier of the clinician.

        Returns:
            The created PatientAssignment record.

        Raises:
            PatientNotFoundError: If no patient exists with the given ID.
            DuplicateAssignmentError: If the clinician is already assigned to the patient.
            DataLayerError: If a database error occurs during persistence.
        """
        if self._patient_repository.get_by_id(patient_id) is None:
            raise PatientNotFoundError(f"Patient {patient_id} not found")

        assignment = self._assignment_repository.assign(patient_id, clinician_id)
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return assignment

    def unassign_clinician(
        self,
        patient_id: uuid.UUID,
        clinician_id: uuid.UUID,
    ) -> bool:
        """Remove an existing clinician-to-patient assignment.

        Args:
            patient_id: Identifier of the patient.
            clinician_id: Logical identifier of the clinician.

        Returns:
            True if the assignment existed and was removed, False otherwise.

        Raises:
            DataLayerError: If a database error occurs during deletion.
        """
        removed = self._assignment_repository.unassign(patient_id, clinician_id)
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return removed

    # endregion

    # region Listing Assignment

    def list_assignments_for_clinician(
        self,
        clinician_id: uuid.UUID,
    ) -> Sequence[PatientAssignment]:
        """List all assignments for a given clinician.

        Args:
            clinician_id: Logical identifier of the clinician.

        Returns:
            Sequence of PatientAssignment records for the clinician.
        """
        return self._assignment_repository.list_by_clinician(clinician_id)


    def list_assignments_for_patient(
        self,
        patient_id: uuid.UUID,
    ) -> Sequence[PatientAssignment]:
        """List all assignments for a given patient.

        Args:
            patient_id: Logical identifier of the patient.

        Returns:
            Sequence of PatientAssignment records for the patient.
        """
        return self._assignment_repository.list_by_patient(patient_id)

    # endregion

# endregion