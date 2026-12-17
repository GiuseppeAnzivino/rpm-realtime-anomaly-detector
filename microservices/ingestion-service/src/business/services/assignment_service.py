"""BUSINESS LAYER (ASSIGNMENT SERVICE)
    Description: Clinician assignment use cases of the Ingestion-Service microservice.
    Responsibility: Validates patient existence and assignment rules before delegating persistence and queries to repositories.
    Independence: Depends only on data repositories, domain models, and application exceptions; knows nothing about HTTP.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Sequence
import uuid

# Third party
from sqlalchemy.exc import IntegrityError

# Data layer
from data.models import Patient, PatientAssignment
from data.repositories import PatientAssignmentRepository, PatientRepository

# Application exceptions
from exceptions import DuplicatePatientError, PatientNotFoundError

# endregion

# region Assignment Service


class AssignmentService:
    """Manage clinician-to-patient assignments."""

    def __init__(
        self,
        assignment_repository: PatientAssignmentRepository,
        patient_repository: PatientRepository,
    ) -> None:
        """Initialize the service.

        Args:
            assignment_repository: Repository managing patient-clinician links.
            patient_repository: Repository used to verify and retrieve patients.
        """
        self._assignment_repository = assignment_repository
        self._patient_repository = patient_repository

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
            DuplicatePatientError: If the clinician is already assigned to the patient.
        """
        if self._patient_repository.get_by_id(patient_id) is None:
            raise PatientNotFoundError(f"Patient {patient_id} not found")

        if self._assignment_repository.exists(patient_id, clinician_id):
            raise DuplicatePatientError(
                f"Clinician {clinician_id} is already assigned to patient {patient_id}"
            )

        try:
            return self._assignment_repository.assign(patient_id, clinician_id)
        except IntegrityError as error:
            if self._assignment_repository.exists(patient_id, clinician_id):
                raise DuplicatePatientError(
                    f"Clinician {clinician_id} is already assigned to patient {patient_id}"
                ) from error
            raise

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
        """
        return self._assignment_repository.unassign(patient_id, clinician_id)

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

    def list_patients_for_clinician(self, clinician_id: uuid.UUID) -> list[Patient]:
        """List all patients assigned to a given clinician.

        Args:
            clinician_id: Logical identifier of the clinician.

        Returns:
            List of Patient models assigned to the clinician.
        """
        patient_ids = self._assignment_repository.list_patient_ids_by_clinician(clinician_id)
        return self._patient_repository.list_by_ids(patient_ids)

# endregion