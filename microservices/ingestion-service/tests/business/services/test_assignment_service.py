"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for AssignmentService.
    Responsibility: Verifies clinician assignment, duplicate/missing-patient error handling,
    unassignment, and listing assignments for a clinician.
    Independence: Mocks repository dependencies; no database or external services required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from unittest.mock import MagicMock
import uuid

# Third party
import pytest

# Business layer
from business.services.assignment_service import AssignmentService

# Data layer
from data.models import Patient, PatientAssignment
from data.repositories import PatientAssignmentRepository, PatientRepository

# Application exceptions
from exceptions import DuplicateAssignmentError, PatientNotFoundError

# endregion

# region Fixtures


@pytest.fixture(name="assignment_repo")
def fixture_assignment_repo() -> MagicMock:
    """Create a mocked PatientAssignmentRepository."""
    return MagicMock(spec=PatientAssignmentRepository)


@pytest.fixture(name="patient_repo")
def fixture_patient_repo() -> MagicMock:
    """Create a mocked PatientRepository."""
    return MagicMock(spec=PatientRepository)


@pytest.fixture(name="service")
def fixture_service(
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
) -> AssignmentService:
    """Create an AssignmentService with mocked repositories."""
    return AssignmentService(
        assignment_repository=assignment_repo,
        patient_repository=patient_repo,
    )


# endregion

# region Assignment Tests


def test_assign_clinician_creates_assignment_when_patient_exists_and_not_assigned(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify assign_clinician persists and returns the assignment on valid input."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    expected = PatientAssignment(patient_id=patient_id, clinician_id=clinician_id)

    patient_repo.get_by_id.return_value = MagicMock(spec=Patient, patient_id=patient_id)
    assignment_repo.assign.return_value = expected

    result = service.assign_clinician(patient_id, clinician_id)

    assert result is expected
    patient_repo.get_by_id.assert_called_once_with(patient_id)
    assignment_repo.assign.assert_called_once_with(patient_id, clinician_id)


def test_assign_clinician_raises_patient_not_found_when_patient_missing(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify assign_clinician raises PatientNotFoundError when patient does not exist."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    patient_repo.get_by_id.return_value = None

    with pytest.raises(PatientNotFoundError):
        service.assign_clinician(patient_id, clinician_id)

    assignment_repo.assign.assert_not_called()


def test_assign_clinician_raises_duplicate_assignment_error(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify assign_clinician propagates DuplicateAssignmentError from repository."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    patient_repo.get_by_id.return_value = MagicMock(spec=Patient, patient_id=patient_id)
    assignment_repo.assign.side_effect = DuplicateAssignmentError("already assigned")

    with pytest.raises(DuplicateAssignmentError):
        service.assign_clinician(patient_id, clinician_id)

    assignment_repo.assign.assert_called_once_with(patient_id, clinician_id)


def test_unassign_clinician_delegates_to_repository(
    service: AssignmentService,
    assignment_repo: MagicMock,
):
    """Verify unassign_clinician delegates and returns repository result."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    assignment_repo.unassign.return_value = True

    assert service.unassign_clinician(patient_id, clinician_id) is True
    assignment_repo.unassign.assert_called_once_with(patient_id, clinician_id)


# endregion

# region Listing Tests


def test_list_assignments_for_clinician_returns_assignments(
    service: AssignmentService,
    assignment_repo: MagicMock,
):
    """Verify list_assignments_for_clinician returns assignments for the clinician."""
    clinician_id = uuid.uuid4()
    items = [
        PatientAssignment(patient_id=uuid.uuid4(), clinician_id=clinician_id),
        PatientAssignment(patient_id=uuid.uuid4(), clinician_id=clinician_id),
    ]
    assignment_repo.list_by_clinician.return_value = items

    result = service.list_assignments_for_clinician(clinician_id)

    assert list(result) == items
    assignment_repo.list_by_clinician.assert_called_once_with(clinician_id)


# endregion