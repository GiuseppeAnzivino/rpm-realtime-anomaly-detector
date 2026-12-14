"""TEST SUITE (UNIT TESTS)
    Description: Tests of the WFDB dataset catalog.
    Responsibility: Verifies that the header of a record is read correctly, that failures are reported with the right error and that successful reads are cached.
    Independence: wfdb.rdheader is replaced by a fake, so no network is needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from types import SimpleNamespace

# Third party
import pytest
import wfdb

# Business layer
from business.services import DatasetCatalog

# Integration layer
from integration.wfdb_dataset_catalog import WfdbDatasetCatalog

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

#endregion

#region Fixtures

@pytest.fixture(name="fake_wfdb")
def fixture_fake_wfdb(monkeypatch):
    """Replace wfdb.rdheader with a fake that serves headers from a dictionary.

        The dictionary is keyed by (pn_dir, record); missing keys raise, as an unreachable record does.
        The list of calls made is available to check the cache.
    """
    headers = {
        ("mitdb", "100"): SimpleNamespace(sig_name=["MLII", "V5"], units=["mV", "mV"], fs=360, sig_len=650000),
    }
    calls = []

    def rdheader(record_name, pn_dir=None):
        calls.append((pn_dir, record_name))
        if (pn_dir, record_name) not in headers:
            raise FileNotFoundError(f"{pn_dir}/{record_name} not available")
        return headers[(pn_dir, record_name)]

    monkeypatch.setattr(wfdb, "rdheader", rdheader)
    return SimpleNamespace(headers=headers, calls=calls)


@pytest.fixture(name="wfdb_catalog")
def fixture_wfdb_catalog(fake_wfdb):
    """Provide a catalog that reads its headers from the fake wfdb."""
    return WfdbDatasetCatalog()

#endregion

#region Get Record Tests

def test_get_record_reads_the_header(wfdb_catalog):
    """Verify that signals, frequency and sample count come from the header."""
    record = wfdb_catalog.get_record("100")

    assert [(signal.code, signal.unit) for signal in record.signals] == [("MLII", "mV"), ("V5", "mV")]
    assert record.sample_rate_hz == 360.0
    assert record.sample_count == 650000


def test_get_record_cleans_the_signal_names(fake_wfdb, wfdb_catalog):
    """Verify that trailing commas and spaces are removed from the signal names."""
    fake_wfdb.headers[("bidmc", "bidmc01")] = SimpleNamespace(
        sig_name=["RESP,", "PLETH, "], units=["pm", "NU"], fs=125, sig_len=60001,
    )

    record = wfdb_catalog.get_record("bidmc01")

    assert [signal.code for signal in record.signals] == ["RESP", "PLETH"]


def test_get_record_uses_the_hand_written_fields(wfdb_catalog):
    """Verify that dataset_source and annotations come from the catalog entry."""
    record = wfdb_catalog.get_record("100")

    assert record.record == "100"
    assert record.dataset_source == "MIT-BIH Arrhythmia"
    assert record.annotations is not None


def test_get_record_unknown(wfdb_catalog):
    """Verify that a record outside the fixed list raises DatasetRecordNotFoundError."""
    with pytest.raises(DatasetRecordNotFoundError):
        wfdb_catalog.get_record("999")


def test_get_record_unreachable(wfdb_catalog):
    """Verify that a supported record that cannot be fetched raises DatasetUnreadableError."""
    with pytest.raises(DatasetUnreadableError):
        wfdb_catalog.get_record("bidmc01")


def test_get_record_malformed_header(fake_wfdb, wfdb_catalog):
    """Verify that a header without the expected fields raises DatasetUnreadableError."""
    fake_wfdb.headers[("mitdb", "100")] = SimpleNamespace()

    with pytest.raises(DatasetUnreadableError):
        wfdb_catalog.get_record("100")

#endregion

#region Cache Tests

def test_successful_reads_are_cached(fake_wfdb, wfdb_catalog):
    """Verify that a record already read is not requested again."""
    first = wfdb_catalog.get_record("100")
    second = wfdb_catalog.get_record("100")

    assert first is second
    assert fake_wfdb.calls == [("mitdb", "100")]


def test_failures_are_not_cached(fake_wfdb, wfdb_catalog):
    """Verify that a record that failed is requested again and can succeed later."""
    with pytest.raises(DatasetUnreadableError):
        wfdb_catalog.get_record("bidmc01")
    fake_wfdb.headers[("bidmc", "bidmc01")] = SimpleNamespace(
        sig_name=["RESP,"], units=["pm"], fs=125, sig_len=60001,
    )

    assert wfdb_catalog.get_record("bidmc01").record == "bidmc01"

#endregion

#region List Records Tests

def test_list_records_skips_unreadable_records(wfdb_catalog):
    """Verify that only the records with a readable header are listed."""
    records = wfdb_catalog.list_records()

    assert [record.record for record in records] == ["100"]

#endregion

#region Protocol Tests

def test_catalog_satisfies_the_protocol(wfdb_catalog):
    """Verify that the WFDB catalog is a DatasetCatalog."""
    assert isinstance(wfdb_catalog, DatasetCatalog)

#endregion