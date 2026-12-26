"""TEST SUITE (UNIT TESTS)
    Description: Tests of the data layer exceptions.
    Responsibility: Verifies the inheritance hierarchy, distinctness, message preservation and pickling of persistence errors.
    Independence: Pure Python exceptions, no database or external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
import pickle

# Third party
import pytest

# Exceptions
from exceptions.data_layer_errors import (
    DataLayerError,
    DuplicateAssignmentError,
    DuplicatePatientError,
    PatientNotFoundError,
)

#endregion

#region Hierarchy Tests

def test_data_layer_error_inherits_from_exception():
    """Verify that DataLayerError is a standard Python exception."""
    assert issubclass(DataLayerError, Exception)


@pytest.mark.parametrize(
    "error_cls",
    [
        DuplicatePatientError,
        PatientNotFoundError,
        DuplicateAssignmentError,
    ],
)
def test_concrete_errors_inherit_from_data_layer_error(error_cls: type[DataLayerError]):
    """Verify that upper layers can catch all persistence errors via DataLayerError."""
    assert issubclass(error_cls, DataLayerError)


def test_concrete_errors_are_distinct_types():
    """Verify that distinct failure modes do not shadow one another in except blocks."""
    error = DuplicatePatientError("duplicate")

    assert not isinstance(error, PatientNotFoundError)
    assert not isinstance(error, DuplicateAssignmentError)

#endregion

#region Behavior & Serialization Tests

@pytest.mark.parametrize(
    "error_cls",
    [
        DataLayerError,
        DuplicatePatientError,
        PatientNotFoundError,
        DuplicateAssignmentError,
    ],
)
def test_errors_preserve_message_and_cause_chain(error_cls: type[DataLayerError]):
    """Verify that messages, args and exception chaining survive re-raising."""
    root_cause = RuntimeError("db timeout")

    with pytest.raises(DataLayerError) as exc_info:
        try:
            raise root_cause
        except RuntimeError as exc:
            raise error_cls("patient operation failed") from exc

    # Keep __cause__ intact so exception handlers can log the underlying driver error
    assert isinstance(exc_info.value, error_cls)
    assert str(exc_info.value) == "patient operation failed"
    assert exc_info.value.args == ("patient operation failed",)
    assert exc_info.value.__cause__ is root_cause


@pytest.mark.parametrize(
    "error_cls",
    [
        DataLayerError,
        DuplicatePatientError,
        PatientNotFoundError,
        DuplicateAssignmentError,
    ],
)
def test_errors_support_multiple_args_and_pickling(error_cls: type[DataLayerError]):
    """Verify that errors keep multiple arguments and round-trip through pickle."""
    original = error_cls("conflict", "Patient 1")
    restored = pickle.loads(pickle.dumps(original))

    assert isinstance(restored, error_cls)
    assert restored.args == ("conflict", "Patient 1")
    assert str(restored) == str(original)

#endregion