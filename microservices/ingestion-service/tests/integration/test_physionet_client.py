"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for PhysioNetClient.
    Responsibility: Verifies constructor validation, PhysioNet record discovery (filtering,
    deduplication, limits, error resilience), WFDB header reading, concurrent header fetching,
    and signal extraction.
    Independence: Mocks WFDB I/O calls via monkeypatch; no network or database required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from types import SimpleNamespace

# Third party
import pytest
import wfdb

# Business layer
from business.models import DatasetRecord, SignalInfo

# Integration layer
from integration.models import DatasetSourceConfig, DiscoveredRecord
from integration.physionet_client import PhysioNetClient

# Application exceptions
from exceptions import DatasetUnreadableError

# endregion

# region Fixtures


@pytest.fixture(name="source_config")
def fixture_source_config() -> DatasetSourceConfig:
    """Provide a sample PhysioNet source configuration."""
    return DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="MIT-BIH record",
        default_annotations="atr",
        max_records=None,
    )


@pytest.fixture(name="discovered_entry")
def fixture_discovered_entry(source_config: DatasetSourceConfig) -> DiscoveredRecord:
    """Provide a sample discovered record entry."""
    return DiscoveredRecord(
        record="100",
        pn_dir=source_config.pn_dir,
        dataset_source=source_config.dataset_source,
        title="MIT-BIH Arrhythmia record 100",
        description="MIT-BIH record (100).",
        annotations=source_config.default_annotations,
    )


# endregion

# region Constructor & Discovery Tests


@pytest.mark.parametrize("invalid_workers", [0, -1, -8])
def test_init_rejects_non_positive_max_workers(invalid_workers: int):
    """Verify PhysioNetClient rejects max_workers less than 1."""
    with pytest.raises(ValueError, match="max_workers must be >= 1"):
        PhysioNetClient(max_workers=invalid_workers)


def test_discover_records_filters_excludes_deduplicates_and_respects_limit(monkeypatch):
    """Verify discover_records respects max_records, trims names, skips blanks, and deduplicates."""
    source = DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="ECG record",
        default_annotations="atr",
        max_records=4,
    )

    def test_get_record_list(pn_dir: str):
        assert pn_dir == "mitdb"
        return [" 100 ", "", "100", "101", "102", "103"]

    monkeypatch.setattr(wfdb, "get_record_list", test_get_record_list)

    client = PhysioNetClient(sources=(source,))
    discovered = client.discover_records()

    assert list(discovered.keys()) == [
        ("mitdb", "100"),
        ("mitdb", "101"),
    ]
    assert discovered[("mitdb", "100")].title == "MIT-BIH Arrhythmia record 100"
    assert discovered[("mitdb", "100")].annotations == "atr"


@pytest.mark.parametrize("exc_type", [OSError, ValueError, RuntimeError])
def test_discover_records_swallows_wfdb_errors_and_continues(
    monkeypatch,
    source_config: DatasetSourceConfig,
    exc_type: type[Exception],
):
    """Verify discover_records logs and skips sources that raise known WFDB errors."""
    broken_source = DatasetSourceConfig(
        pn_dir="broken-dir",
        dataset_source="Broken",
        description_prefix="Broken",
        default_annotations=None,
    )

    def test_get_record_list(pn_dir: str):
        if pn_dir == "broken-dir":
            raise exc_type("network failure")
        return ["100"]

    monkeypatch.setattr(wfdb, "get_record_list", test_get_record_list)

    client = PhysioNetClient(sources=(broken_source, source_config))
    discovered = client.discover_records()

    assert list(discovered.keys()) == [("mitdb", "100")]


def test_discover_records_handles_empty_list(monkeypatch, source_config: DatasetSourceConfig):
    """Verify discover_records returns an empty mapping when no records are returned."""
    monkeypatch.setattr(wfdb, "get_record_list", lambda _pn_dir: [])

    client = PhysioNetClient(sources=(source_config,))
    assert client.discover_records() == {}


# endregion

# region Header Reading & Concurrency Tests


def test_read_header_returns_domain_record(monkeypatch, discovered_entry: DiscoveredRecord):
    """Verify read_header parses WFDB header fields and signals into DatasetRecord."""
    header = SimpleNamespace(
        sig_name=["MLII,", " V5 "],
        units=["mV", " mV "],
        fs=360.0,
        sig_len=650000,
    )

    def test_rdheader(record: str, pn_dir: str):
        assert record == "100"
        assert pn_dir == "mitdb"
        return header

    monkeypatch.setattr(wfdb, "rdheader", test_rdheader)

    record = PhysioNetClient.read_header(discovered_entry)

    assert isinstance(record, DatasetRecord)
    assert record.record == "100"
    assert record.dataset_source == "MIT-BIH Arrhythmia"
    assert record.sample_rate_hz == 360.0
    assert record.sample_count == 650000
    assert record.annotations == "atr"
    assert record.signals == (
        SignalInfo(code="MLII", unit="mV"),
        SignalInfo(code="V5", unit="mV"),
    )


@pytest.mark.parametrize("exc_type", [OSError, ValueError, RuntimeError])
def test_read_header_wraps_wfdb_errors_as_dataset_unreadable(
    monkeypatch,
    discovered_entry: DiscoveredRecord,
    exc_type: type[Exception],
):
    """Verify read_header translates WFDB read errors into DatasetUnreadableError."""
    def test_rdheader(_record: str, pn_dir: str):
        raise exc_type("corrupt header")

    monkeypatch.setattr(wfdb, "rdheader", test_rdheader)

    with pytest.raises(DatasetUnreadableError, match="Header of record 100 unreadable"):
        PhysioNetClient.read_header(discovered_entry)


def test_fetch_headers_returns_empty_list_for_empty_input():
    """Verify fetch_headers short-circuits on empty iterables."""
    client = PhysioNetClient()
    assert client.fetch_headers([]) == []


@pytest.mark.parametrize("invalid_workers", [0, -2])
def test_fetch_headers_rejects_non_positive_max_workers(
    discovered_entry: DiscoveredRecord,
    invalid_workers: int,
):
    """Verify fetch_headers rejects max_workers less than 1."""
    client = PhysioNetClient()
    with pytest.raises(ValueError, match="max_workers must be >= 1"):
        client.fetch_headers([discovered_entry], max_workers=invalid_workers)


def test_fetch_headers_collects_mixed_success_and_errors(
    monkeypatch,
    source_config: DatasetSourceConfig,
    discovered_entry: DiscoveredRecord,
):
    """Verify fetch_headers preserves per-entry success and DatasetUnreadableError results."""
    failing_entry = DiscoveredRecord(
        record="101",
        pn_dir=source_config.pn_dir,
        dataset_source=source_config.dataset_source,
        title="MIT-BIH Arrhythmia record 101",
        description="MIT-BIH record (101).",
        annotations=None,
    )

    def test_rdheader(record: str, pn_dir: str):
        if record == "101":
            raise OSError("missing .hea")
        return SimpleNamespace(sig_name=["MLII"], units=["mV"], fs=360.0, sig_len=1000)

    monkeypatch.setattr(wfdb, "rdheader", test_rdheader)

    client = PhysioNetClient(max_workers=2)
    results = client.fetch_headers([discovered_entry, failing_entry])

    by_record = {item.entry.record: item for item in results}
    assert by_record["100"].record is not None
    assert by_record["100"].record.record == "100"
    assert by_record["100"].error is None

    assert by_record["101"].record is None
    assert isinstance(by_record["101"].error, DatasetUnreadableError)


# endregion

# region Parsing Tests


def test_extract_signals_handles_missing_and_none_units():
    """Verify _extract_signals tolerates missing attributes and None units."""
    header = SimpleNamespace(sig_name=["ECG,", "ABP"], units=["mV", None])
    assert PhysioNetClient._extract_signals(header) == (
        SignalInfo(code="ECG", unit="mV"),
        SignalInfo(code="ABP", unit=""),
    )

    empty_header = SimpleNamespace()
    assert PhysioNetClient._extract_signals(empty_header) == ()


# endregion