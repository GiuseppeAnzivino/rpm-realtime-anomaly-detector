"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the exceptions package.
    Responsibility: Verifies that the package exports exactly the application errors and that each one is the very class defined in its module.
    Independence: Plain classes, no fixtures needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Application exceptions
import exceptions
from exceptions import data_layer_errors, dataset_errors

#endregion

DATA_LAYER_ERRORS = [
    "DataLayerError",
    "DuplicateAssignmentError",
    "DuplicatePatientError",
    "PatientNotFoundError",
]
DATASET_ERRORS = [
    "DatasetError",
    "DatasetRecordNotFoundError",
    "DatasetUnreadableError",
    "InvalidSignalSelectionError",
]

#region Package Export Tests

def test_package_exports_exactly_the_application_errors():
    """Verify that the public interface lists every error and nothing else."""
    assert set(exceptions.__all__) == set(DATA_LAYER_ERRORS + DATASET_ERRORS)


@pytest.mark.parametrize("name", DATA_LAYER_ERRORS)
def test_data_layer_errors_are_reexported(name):
    """Verify that the package exposes the very classes defined in data_layer_errors."""
    assert getattr(exceptions, name) is getattr(data_layer_errors, name)


@pytest.mark.parametrize("name", DATASET_ERRORS)
def test_dataset_errors_are_reexported(name):
    """Verify that the package exposes the very classes defined in dataset_errors."""
    assert getattr(exceptions, name) is getattr(dataset_errors, name)

#endregion