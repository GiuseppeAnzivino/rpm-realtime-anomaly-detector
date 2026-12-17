"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for AssignmentService.
    Responsibility: Verifies clinician assignment, duplicate/missing-patient error handling,
    unassignment, and listing assignments or assigned patients for a clinician.
    Independence: Mocks repository dependencies; no database or external services required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from unittest.mock import MagicMock
import uuid

# Third party
import pytest
from sqlalchemy.exc import IntegrityError

# Business layer
from business.services.assignment_service import AssignmentService

# Data layer
from data.models import Patient, PatientAssignment
from data.repositories import PatientAssignmentRepository, PatientRepository

# Application exceptions
from exceptions import DuplicatePatientError, PatientNotFoundError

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
    assignment_repo.exists.return_value = False
    assignment_repo.assign.return_value = expected

    result = service.assign_clinician(patient_id, clinician_id)

    assert result is expected
    patient_repo.get_by_id.assert_called_once_with(patient_id)
    assignment_repo.exists.assert_called_once_with(patient_id, clinician_id)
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

    assignment_repo.exists.assert_not_called()
    assignment_repo.assign.assert_not_called()


def test_assign_clinician_raises_duplicate_error_when_already_assigned(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify assign_clinician raises DuplicatePatientError if assignment already exists."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    patient_repo.get_by_id.return_value = MagicMock(spec=Patient, patient_id=patient_id)
    assignment_repo.exists.return_value = True

    with pytest.raises(DuplicatePatientError):
        service.assign_clinician(patient_id, clinician_id)

    assignment_repo.assign.assert_not_called()


def test_assign_clinician_maps_concurrent_duplicate_integrity_error(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify concurrent IntegrityError on duplicate assignment maps to DuplicatePatientError."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    patient_repo.get_by_id.return_value = MagicMock(spec=Patient, patient_id=patient_id)
    assignment_repo.exists.side_effect = [False, True]
    assignment_repo.assign.side_effect = IntegrityError("dup", {}, Exception("dup"))

    with pytest.raises(DuplicatePatientError):
        service.assign_clinician(patient_id, clinician_id)


def test_assign_clinician_reraises_unrelated_integrity_error(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify unrelated IntegrityError is not swallowed or misclassified."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()
    patient_repo.get_by_id.return_value = MagicMock(spec=Patient, patient_id=patient_id)
    assignment_repo.exists.side_effect = [False, False]
    original_error = IntegrityError("err", {}, Exception("err"))
    assignment_repo.assign.side_effect = original_error

    with pytest.raises(IntegrityError) as exc_info:
        service.assign_clinician(patient_id, clinician_id)

    assert exc_info.value is original_error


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


def test_list_patients_for_clinician_fetches_patients_by_assigned_ids(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify list_patients_for_clinician resolves IDs first and loads matching patients."""
    clinician_id = uuid.uuid4()
    id_1 = uuid.uuid4()
    id_2 = uuid.uuid4()
    p1 = MagicMock(spec=Patient, patient_id=id_1)
    p2 = MagicMock(spec=Patient, patient_id=id_2)

    assignment_repo.list_patient_ids_by_clinician.return_value = [id_1, id_2]
    patient_repo.list_by_ids.return_value = [p1, p2]

    result = service.list_patients_for_clinician(clinician_id)

    assert result == [p1, p2]
    assignment_repo.list_patient_ids_by_clinician.assert_called_once_with(clinician_id)
    patient_repo.list_by_ids.assert_called_once_with([id_1, id_2])


def test_list_patients_for_clinician_returns_empty_when_no_assignments(
    service: AssignmentService,
    assignment_repo: MagicMock,
    patient_repo: MagicMock,
):
    """Verify list_patients_for_clinician returns [] when clinician has no assignments."""
    clinician_id = uuid.uuid4()
    assignment_repo.list_patient_ids_by_clinician.return_value = []
    patient_repo.list_by_ids.return_value = []

    result = service.list_patients_for_clinician(clinician_id)

    assert result == []
    assignment_repo.list_patient_ids_by_clinician.assert_called_once_with(clinician_id)
    patient_repo.list_by_ids.assert_called_once_with([])


# endregion