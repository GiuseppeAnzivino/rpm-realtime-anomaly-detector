"""TEST SUITE (UNIT TESTS)
    Description: Tests of the dataset errors of the Ingestion-Service.
    Responsibility: Verifies the hierarchy, the independence from the data layer errors, the messages and the public export.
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
    DatasetError,
    DatasetRecordNotFoundError,
    DatasetUnreadableError,
    InvalidSignalSelectionError,
    dataset_errors,
)

#endregion

SPECIFIC_ERRORS = [
    DatasetRecordNotFoundError,
    DatasetUnreadableError,
    InvalidSignalSelectionError,
]

#region Hierarchy Tests

def test_dataset_error_is_an_exception():
    """Verify that the base class is a standard exception."""
    assert issubclass(DatasetError, Exception)


@pytest.mark.parametrize("error_class", SPECIFIC_ERRORS)
def test_specific_errors_are_dataset_errors(error_class):
    """Verify that all dataset errors can be handled with a single except."""
    assert issubclass(error_class, DatasetError)


def test_dataset_and_data_layer_errors_are_independent():
    """Verify that dataset errors and data layer errors do not inherit from each other."""
    assert not issubclass(DatasetError, DataLayerError)
    assert not issubclass(DataLayerError, DatasetError)

#endregion

#region Message Tests

@pytest.mark.parametrize("error_class", [DatasetError, *SPECIFIC_ERRORS])
def test_errors_keep_their_message(error_class):
    """Verify that the message given at creation is preserved."""
    assert str(error_class("something went wrong")) == "something went wrong"

#endregion

#region Package Tests

@pytest.mark.parametrize(
    "name",
    [
        "DatasetError",
        "DatasetRecordNotFoundError",
        "DatasetUnreadableError",
        "InvalidSignalSelectionError",
    ],
)
def test_package_reexports_the_same_classes(name):
    """Verify that the package exposes the very classes defined in the module."""
    assert getattr(exceptions, name) is getattr(dataset_errors, name)

#endregion