"""TEST SUITE (UNIT TESTS)
    Description: Tests of the WFDB dataset catalog.
    Responsibility: Verifies that the header of a record is read correctly and that unknown, missing and malformed records are reported with the right error.
    Independence: Writes small .hea files in a temporary directory, no real dataset needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Business layer
from business.services.dataset_catalog import DatasetCatalog

# Integration layer
from integration.wfdb_dataset_catalog import WfdbDatasetCatalog

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

#endregion

#region Fixtures

@pytest.fixture(name="data_dir")
def fixture_data_dir(tmp_path):
    """Provide a data directory with the header of record 100 only."""
    directory = tmp_path / "mitdb"
    directory.mkdir()
    (directory / "100.hea").write_text(
        "100 2 360 650000\n"
        "100.dat 212 200/mV 11 1024 995 -22131 0 MLII\n"
        "100.dat 212 200/mV 11 1024 1011 20052 0 V5\n"
    )
    return tmp_path


@pytest.fixture(name="wfdb_catalog")
def fixture_wfdb_catalog(data_dir):
    """Provide a catalog that reads from the temporary data directory."""
    return WfdbDatasetCatalog(data_dir)

#endregion

#region Get Record Tests

def test_get_record_reads_the_header(wfdb_catalog):
    """Verify that signals, frequency and sample count come from the header."""
    record = wfdb_catalog.get_record("100")

    assert [(signal.code, signal.unit) for signal in record.signals] == [("MLII", "mV"), ("V5", "mV")]
    assert record.sample_rate_hz == 360.0
    assert record.sample_count == 650000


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


def test_get_record_missing_file(wfdb_catalog):
    """Verify that a supported record without its file raises DatasetUnreadableError."""
    with pytest.raises(DatasetUnreadableError):
        wfdb_catalog.get_record("bidmc01")


def test_get_record_malformed_header(data_dir, wfdb_catalog):
    """Verify that a malformed header raises DatasetUnreadableError."""
    (data_dir / "mitdb" / "100.hea").write_text("not a header")

    with pytest.raises(DatasetUnreadableError):
        wfdb_catalog.get_record("100")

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