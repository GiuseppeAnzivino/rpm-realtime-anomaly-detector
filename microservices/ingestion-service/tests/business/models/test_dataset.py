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
from business.models.dataset import DatasetRecord, SignalInfo

#endregion

#region Dataset Record Tests

def test_signal_codes_returns_the_codes(record_100):
    """Verify that signal_codes contains the code of every signal."""
    assert record_100.signal_codes == frozenset({"MLII", "V5"})


def test_signal_codes_deduplicates_and_handles_empty_signals(record_100):
    """Verify that signal_codes deduplicates channels and returns an empty frozenset when empty."""
    duplicated = dataclasses.replace(
        record_100,
        signals=(SignalInfo("MLII", "mV"), SignalInfo("MLII", "mV")),
    )
    empty = dataclasses.replace(record_100, signals=())

    assert duplicated.signal_codes == frozenset({"MLII"})
    assert empty.signal_codes == frozenset()


def test_annotations_default_is_none():
    """Verify that DatasetRecord defaults annotations to None."""
    record = DatasetRecord(
        record="101",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Test record",
        signals=(SignalInfo("MLII", "mV"),),
        sample_rate_hz=360.0,
        sample_count=1000,
    )

    assert record.annotations is None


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