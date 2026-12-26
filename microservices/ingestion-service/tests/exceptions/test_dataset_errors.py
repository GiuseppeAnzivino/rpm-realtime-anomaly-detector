"""TEST SUITE (UNIT TESTS)
    Description: Tests of the dataset exceptions.
    Responsibility: Verifies the inheritance hierarchy, distinctness, message preservation and pickling of dataset errors.
    Independence: Pure Python exceptions, no database or external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
import pickle

# Third party
import pytest

# Exceptions
from exceptions.dataset_errors import (
    DatasetError,
    DatasetRecordNotFoundError,
    DatasetUnreadableError,
    InvalidSignalSelectionError,
)

#endregion

#region Hierarchy Tests

def test_dataset_error_inherits_from_exception():
    """Verify that DatasetError is a standard Python exception."""
    assert issubclass(DatasetError, Exception)


@pytest.mark.parametrize(
    "error_cls",
    [
        DatasetRecordNotFoundError,
        DatasetUnreadableError,
        InvalidSignalSelectionError,
    ],
)
def test_concrete_errors_inherit_from_dataset_error(error_cls: type[DatasetError]):
    """Verify that upper layers can catch all dataset errors via DatasetError."""
    assert issubclass(error_cls, DatasetError)


def test_concrete_errors_are_distinct_types():
    """Verify that storage and request errors do not shadow one another."""
    error = DatasetUnreadableError("corrupt header")

    assert not isinstance(error, DatasetRecordNotFoundError)
    assert not isinstance(error, InvalidSignalSelectionError)

#endregion

#region Behavior & Serialization Tests

@pytest.mark.parametrize(
    "error_cls",
    [
        DatasetError,
        DatasetRecordNotFoundError,
        DatasetUnreadableError,
        InvalidSignalSelectionError,
    ],
)
def test_errors_preserve_message_and_cause_chain(error_cls: type[DatasetError]):
    """Verify that messages, args and exception chaining survive re-raising."""
    root_cause = OSError("permission denied")

    with pytest.raises(DatasetError) as exc_info:
        try:
            raise root_cause
        except OSError as exc:
            raise error_cls("record 100 unreadable") from exc

    # Preserve __cause__ so handlers can distinguish I/O failures from missing records
    assert isinstance(exc_info.value, error_cls)
    assert str(exc_info.value) == "record 100 unreadable"
    assert exc_info.value.args == ("record 100 unreadable",)
    assert exc_info.value.__cause__ is root_cause


@pytest.mark.parametrize(
    "error_cls",
    [
        DatasetError,
        DatasetRecordNotFoundError,
        DatasetUnreadableError,
        InvalidSignalSelectionError,
    ],
)
def test_errors_support_multiple_args_and_pickling(error_cls: type[DatasetError]):
    """Verify that errors keep multiple arguments and round-trip through pickle."""
    original = error_cls("100", "MLII")
    restored = pickle.loads(pickle.dumps(original))

    assert isinstance(restored, error_cls)
    assert restored.args == ("100", "MLII")
    assert str(restored) == str(original)

#endregion