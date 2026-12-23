"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for HeaderFetchResult.
    Responsibility: Verifies success/error/pending states, ok property semantics,
    mutually exclusive payload validation, and immutability.
    Independence: Pure unit tests; no database, network, or external fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import dataclasses

# Third party
import pytest

# Business layer
from business.models import DatasetRecord, SignalInfo

# Integration models
from integration.models.header_fetch import HeaderFetchResult
from integration.models.physionet_sources import DiscoveredRecord

# Application exceptions
from exceptions import DatasetUnreadableError

# endregion

# region Fixtures


@pytest.fixture(name="entry")
def fixture_entry() -> DiscoveredRecord:
    """Provide a sample discovered record entry."""
    return DiscoveredRecord(
        record="100",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH Arrhythmia record 100",
        description="PhysioNet MIT-BIH Arrhythmia recording (100).",
        annotations="atr",
    )


@pytest.fixture(name="dataset_record")
def fixture_dataset_record() -> DatasetRecord:
    """Provide a sample domain DatasetRecord."""
    return DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH Arrhythmia record 100",
        description="PhysioNet MIT-BIH Arrhythmia recording (100).",
        signals=(SignalInfo(code="MLII", unit="mV"),),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="atr",
    )


# endregion

# region State & Property Tests


def test_header_fetch_result_success_sets_ok_true(
    entry: DiscoveredRecord,
    dataset_record: DatasetRecord,
):
    """Verify ok is True when record is present and error is None."""
    result = HeaderFetchResult(entry=entry, record=dataset_record)

    assert result.entry == entry
    assert result.record == dataset_record
    assert result.error is None
    assert result.ok is True


def test_header_fetch_result_failure_sets_ok_false(entry: DiscoveredRecord):
    """Verify ok is False when error is present and record is None."""
    error = DatasetUnreadableError("Header of record 100 unreadable")
    result = HeaderFetchResult(entry=entry, error=error)

    assert result.entry == entry
    assert result.record is None
    assert result.error is error
    assert result.ok is False


def test_header_fetch_result_empty_payload_sets_ok_false(entry: DiscoveredRecord):
    """Verify ok is False when neither record nor error is provided."""
    result = HeaderFetchResult(entry=entry)

    assert result.record is None
    assert result.error is None
    assert result.ok is False


# endregion

# region Validation & Immutability Tests


def test_header_fetch_result_rejects_both_record_and_error(
    entry: DiscoveredRecord,
    dataset_record: DatasetRecord,
):
    """Verify HeaderFetchResult raises ValueError if both record and error are set."""
    error = DatasetUnreadableError("Header of record 100 unreadable")

    with pytest.raises(ValueError, match="cannot set both record and error"):
        HeaderFetchResult(entry=entry, record=dataset_record, error=error)


def test_header_fetch_result_is_immutable(
    entry: DiscoveredRecord,
    dataset_record: DatasetRecord,
):
    """Verify HeaderFetchResult cannot be mutated after creation."""
    result = HeaderFetchResult(entry=entry, record=dataset_record)

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.error = DatasetUnreadableError("mutated")


# endregion