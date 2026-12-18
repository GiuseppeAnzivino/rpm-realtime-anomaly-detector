"""TEST SUITE (UNIT TESTS)
    Description: Tests of the data layer errors of the Ingestion-Service.
    Responsibility: Verifies the hierarchy, the messages and the public export of the errors.
    Independence: Plain classes, no fixtures needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Application exceptions
import exceptions
from exceptions import (
    DataLayerError,
    DuplicateAssignmentError,
    DuplicatePatientError,
    PatientNotFoundError,
    data_layer_errors,
)

#endregion

#region Hierarchy Tests

def test_data_layer_error_is_an_exception():
    """Verify that the base class is a standard exception."""
    assert issubclass(DataLayerError, Exception)


def test_duplicate_patient_error_is_a_data_layer_error():
    """Verify that all data layer errors can be handled with a single except."""
    assert issubclass(DuplicatePatientError, DataLayerError)


def test_patient_not_found_error_is_a_data_layer_error():
    """Verify that PatientNotFoundError inherits from DataLayerError."""
    assert issubclass(PatientNotFoundError, DataLayerError)

def test_duplicate_assignment_error_is_a_data_layer_error():
    """Verify that DuplicateAssignmentError inherits from DataLayerError."""
    assert issubclass(DuplicateAssignmentError, DataLayerError)

#endregion

#region Message Tests

@pytest.mark.parametrize(
    "error_class",
    [
        DataLayerError,
        DuplicateAssignmentError,
        DuplicatePatientError,
        PatientNotFoundError,
    ],
)
def test_errors_keep_their_message(error_class):
    """Verify that the message given at creation is preserved."""
    assert str(error_class("something went wrong")) == "something went wrong"

#endregion

#region Package Tests

@pytest.mark.parametrize(
    "name",
    [
        "DataLayerError",
        "DuplicateAssignmentError",
        "DuplicatePatientError",
        "PatientNotFoundError",
    ],
)
def test_package_reexports_the_same_classes(name):
    """Verify that the package exposes the very classes defined in the module."""
    assert getattr(exceptions, name) is getattr(data_layer_errors, name)

#endregion