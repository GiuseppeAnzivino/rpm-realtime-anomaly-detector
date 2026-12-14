"""TEST SUITE (UNIT TESTS)
    Description: Tests of the dataset value objects.
    Responsibility: Verifies the signal codes, the default of the annotations and the immutability.
    Independence: No database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import dataclasses

# Third party
import pytest

# Business layer
from business.models.dataset import SignalInfo

#endregion

#region Dataset Record Tests

def test_signal_codes_returns_the_codes(record_100):
    """Verify that signal_codes contains the code of every signal."""
    assert record_100.signal_codes == frozenset({"MLII", "V5"})


def test_annotations_can_be_none(record_100):
    """Verify that a record without annotations has None."""
    record = dataclasses.replace(record_100, annotations=None)
    assert record.annotations is None

#endregion

#region Immutability Tests

def test_dataset_record_is_immutable(record_100):
    """Verify that a dataset record cannot be modified."""
    with pytest.raises(dataclasses.FrozenInstanceError):
        record_100.record = "101"


def test_signal_info_is_immutable():
    """Verify that a signal info cannot be modified."""
    with pytest.raises(dataclasses.FrozenInstanceError):
        SignalInfo("MLII", "mV").unit = "V"

#endregion