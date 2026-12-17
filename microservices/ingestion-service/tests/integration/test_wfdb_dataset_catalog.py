"""TESTS (WFDB DATASET CATALOG)
    Description: Unit test suite for the database-backed catalog seeded from PhysioNet via WFDB.
    Responsibility: Verifies record discovery, header reading, seeding with progress, skip logic, batching, and catalog lookups.
    Independence: Exercises WfdbDatasetCatalog with a mocked wfdb library, repository and session, no network.
"""

from __future__ import annotations

#region Import

# Standard library
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, call

# Third party
import pytest

# Business layer
from business.models import DatasetRecord, SignalInfo

# Integration layer
import integration.wfdb_dataset_catalog as catalog_module
from integration.wfdb_dataset_catalog import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    WfdbDatasetCatalog,
)

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

#endregion

#region Fixtures

@pytest.fixture(name="session")
def fixture_session():
    """Provide a mocked database session."""
    return Mock()


@pytest.fixture(name="source")
def fixture_source():
    """Provide a PhysioNet source configuration."""
    return DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="PhysioNet MIT-BIH recording",
        default_annotations="WFDB annotations",
    )


@pytest.fixture(name="catalog")
def fixture_catalog(session, source):
    """Provide a catalog bound to a fixed session and a single source."""
    return WfdbDatasetCatalog(session, sources=(source,))


@pytest.fixture(name="repository_class")
def fixture_repository_class(monkeypatch):
    """Replace the catalog repository class with a mock."""
    repository_class = Mock()
    monkeypatch.setattr(catalog_module, "CatalogRepository", repository_class)
    return repository_class


@pytest.fixture(name="upserted_batches")
def fixture_upserted_batches():
    """Collect snapshots of rows passed to upsert_many before batch clearing."""
    return []


@pytest.fixture(name="repo")
def fixture_repo(repository_class, upserted_batches):
    """Provide the mocked repository instance returned by the patched class."""
    repo = repository_class.return_value
    repo.list_all.return_value = []

    def capture_upsert(rows):
        upserted_batches.append([dict(row) for row in rows])
        return len(rows)

    repo.upsert_many.side_effect = capture_upsert
    return repo


@pytest.fixture(name="wfdb_mock")
def fixture_wfdb_mock(monkeypatch):
    """Replace the wfdb library used by the catalog with a mock."""
    wfdb_mock = Mock()
    wfdb_mock.get_record_list.return_value = []
    monkeypatch.setattr(catalog_module, "wfdb", wfdb_mock)
    return wfdb_mock


@pytest.fixture(name="make_header")
def fixture_make_header():
    """Provide a factory of WFDB-like record headers."""
    def make(sig_name=("MLII", "V1"), units=("mV", "mV"), fs=360, sig_len=650000):
        return SimpleNamespace(sig_name=sig_name, units=units, fs=fs, sig_len=sig_len)

    return make


@pytest.fixture(name="make_row")
def fixture_make_row():
    """Provide a factory of database catalog rows."""
    def make(**overrides):
        values = {
            "record_id": "100",
            "dataset_code": "mitdb",
            "dataset_name": "MIT-BIH Arrhythmia",
            "title": "MIT-BIH record 100",
            "description": "desc",
            "sample_rate_hz": 360,
            "sample_count": 650000,
            "annotations": "ann",
            "signals": [{"code": "MLII", "unit": "mV"}],
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    return make


@pytest.fixture(name="entry")
def fixture_entry():
    """Provide a discovered record entry."""
    return catalog_module._DiscoveredRecord(
        record="100",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH Arrhythmia record 100",
        description="PhysioNet MIT-BIH recording (100).",
        annotations="WFDB annotations",
    )


@pytest.fixture(name="domain_record")
def fixture_domain_record():
    """Provide a domain record with one signal."""
    return DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH Arrhythmia record 100",
        description="PhysioNet MIT-BIH recording (100).",
        signals=(SignalInfo(code="MLII", unit="mV"),),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="WFDB annotations",
    )


@pytest.fixture(name="seed_repo")
def fixture_seed_repo(wfdb_mock, repo, make_header):
    """Prepare two readable records on PhysioNet and return the mocked repository."""
    wfdb_mock.get_record_list.return_value = ["100", "101"]
    wfdb_mock.rdheader.return_value = make_header()
    return repo

#endregion

#region Construction and Source Tests

def test_requires_a_session_or_a_session_factory():
    """Ensure the catalog cannot be built without any way to open a session."""
    with pytest.raises(ValueError, match="session_factory or session"):
        WfdbDatasetCatalog()


def test_rejects_non_positive_batch_size(session, source):
    """Ensure batch_size must be at least 1."""
    with pytest.raises(ValueError, match="batch_size"):
        WfdbDatasetCatalog(session, sources=(source,), batch_size=0)


def test_rejects_non_positive_max_workers(session, source):
    """Ensure max_workers must be at least 1."""
    with pytest.raises(ValueError, match="max_workers"):
        WfdbDatasetCatalog(session, sources=(source,), max_workers=0)


def test_default_sources_cover_mitdb_and_bidmc():
    """Ensure the default configuration targets the two supported PhysioNet datasets."""
    assert [source.pn_dir for source in DEFAULT_SOURCES] == ["mitdb", "bidmc"]

#endregion

#region Session Handling Tests

def test_repository_is_built_on_the_catalog_session(catalog, session, repository_class, repo):
    """Ensure the repository works on the session of the catalog."""
    repo.list_all.return_value = []

    catalog.list_records()

    repository_class.assert_called_once_with(session)


def test_fixed_session_is_not_closed(catalog, session, repo):
    """Ensure a session provided by the caller is left open."""
    repo.list_all.return_value = []

    catalog.list_records()

    session.close.assert_not_called()


def test_factory_session_is_closed_after_use(session, repo):
    """Ensure a session opened from the factory is closed after the operation."""
    repo.list_all.return_value = []
    catalog = WfdbDatasetCatalog(session_factory=Mock(return_value=session))

    assert catalog.list_records() == ()

    session.close.assert_called_once_with()


def test_factory_session_is_closed_when_the_repository_fails(session, repo):
    """Ensure the factory session is closed even if the repository raises."""
    repo.list_all.side_effect = RuntimeError("db down")
    catalog = WfdbDatasetCatalog(session_factory=Mock(return_value=session))

    with pytest.raises(RuntimeError, match="db down"):
        catalog.list_records()

    session.close.assert_called_once_with()


def test_a_new_session_is_opened_for_each_operation(repo):
    """Ensure every operation asks the factory for its own session."""
    repo.list_all.return_value = []
    factory = Mock(side_effect=[Mock(), Mock()])
    catalog = WfdbDatasetCatalog(session_factory=factory)

    catalog.list_records()
    catalog.list_records()

    assert factory.call_count == 2

#endregion

#region Listing and Conversion Tests

def test_list_records_converts_rows_to_domain_records(catalog, repo, make_row):
    """Ensure database rows are returned as an ordered tuple of domain records."""
    repo.list_all.return_value = [make_row(), make_row(record_id="101")]

    records = catalog.list_records()

    assert isinstance(records, tuple)
    assert [record.record for record in records] == ["100", "101"]
    assert records[0] == DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH record 100",
        description="desc",
        signals=(SignalInfo(code="MLII", unit="mV"),),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="ann",
    )


def test_signals_given_as_objects_are_supported(catalog, repo, make_row):
    """Ensure signals stored as objects instead of dictionaries are converted."""
    repo.list_all.return_value = [make_row(signals=[SimpleNamespace(code="II", unit="mV")])]

    record = catalog.list_records()[0]

    assert record.signals == (SignalInfo(code="II", unit="mV"),)


def test_signal_without_unit_gets_an_empty_unit(catalog, repo, make_row):
    """Ensure a signal dictionary without unit is converted with an empty unit."""
    repo.list_all.return_value = [make_row(signals=[{"code": "II"}])]

    assert catalog.list_records()[0].signals == (SignalInfo(code="II", unit=""),)


def test_row_without_signals_gets_an_empty_tuple(catalog, repo, make_row):
    """Ensure a row with no signals is converted with an empty signal tuple."""
    repo.list_all.return_value = [make_row(signals=None)]

    assert catalog.list_records()[0].signals == ()


def test_missing_optional_columns_use_fallbacks(catalog, repo, make_row):
    """Ensure empty source name, title and description fall back to derived values."""
    repo.list_all.return_value = [make_row(dataset_name=None, title=None, description=None)]

    record = catalog.list_records()[0]

    assert record.dataset_source == "mitdb"
    assert record.title == "mitdb record 100"
    assert record.description == ""


def test_numeric_columns_are_converted(catalog, repo, make_row):
    """Ensure sample rate and sample count are converted to float and int."""
    repo.list_all.return_value = [make_row(sample_rate_hz="250.5", sample_count="1000")]

    record = catalog.list_records()[0]

    assert record.sample_rate_hz == 250.5
    assert record.sample_count == 1000

#endregion

#region Record Lookup Tests

def test_get_record_uses_the_repository_lookup(catalog, repo, make_row):
    """Ensure a record is read through the repository lookup by identifier."""
    repo.get_by_record_id.return_value = make_row()

    record = catalog.get_record("100")

    assert record.record == "100"
    repo.get_by_record_id.assert_called_once_with("100")


def test_get_record_raises_when_the_record_is_missing(catalog, repo):
    """Ensure an unknown record identifier raises the not-found error."""
    repo.get_by_record_id.return_value = None

    with pytest.raises(DatasetRecordNotFoundError, match="999"):
        catalog.get_record("999")


def test_get_record_scans_the_list_without_a_direct_lookup(catalog, repository_class, make_row):
    """Ensure the record is found by scanning when the repository has no direct lookup."""
    repository_class.return_value = Mock(spec=["list_all"])
    repository_class.return_value.list_all.return_value = [make_row(), make_row(record_id="101")]

    assert catalog.get_record("101").record == "101"


def test_get_record_scan_raises_when_the_record_is_missing(catalog, repository_class, make_row):
    """Ensure the scan fallback raises the not-found error for an unknown record."""
    repository_class.return_value = Mock(spec=["list_all"])
    repository_class.return_value.list_all.return_value = [make_row()]

    with pytest.raises(DatasetRecordNotFoundError):
        catalog.get_record("999")


def test_get_record_closes_the_factory_session_when_not_found(session, repo):
    """Ensure the factory session is closed when the lookup fails."""
    repo.get_by_record_id.return_value = None
    catalog = WfdbDatasetCatalog(session_factory=Mock(return_value=session))

    with pytest.raises(DatasetRecordNotFoundError):
        catalog.get_record("999")

    session.close.assert_called_once_with()

#endregion

#region Record Discovery Tests

def test_discovery_builds_entries_from_the_record_list(catalog, wfdb_mock, source):
    """Ensure each listed record becomes an entry keyed by directory and identifier."""
    wfdb_mock.get_record_list.return_value = ["100", "101"]

    found = catalog._discover_records((source,))

    assert list(found) == [("mitdb", "100"), ("mitdb", "101")]
    entry = found[("mitdb", "100")]
    assert entry.dataset_source == "MIT-BIH Arrhythmia"
    assert entry.title == "MIT-BIH Arrhythmia record 100"
    assert entry.description == "PhysioNet MIT-BIH recording (100)."
    assert entry.annotations == "WFDB annotations"
    wfdb_mock.get_record_list.assert_called_once_with("mitdb")


def test_discovery_strips_names_and_skips_blank_ones(catalog, wfdb_mock, source):
    """Ensure names are trimmed, converted to text, and blank names are ignored."""
    wfdb_mock.get_record_list.return_value = [" 100 ", "", "   ", 101]

    found = catalog._discover_records((source,))

    assert list(found) == [("mitdb", "100"), ("mitdb", "101")]


def test_discovery_excludes_bidmc_numeric_records(catalog, wfdb_mock):
    """Ensure BIDMC numerics companions are hidden, whatever their letter case."""
    bidmc = DatasetSourceConfig("bidmc", "BIDMC", "PhysioNet BIDMC recording")
    wfdb_mock.get_record_list.return_value = ["bidmc01", "bidmc01n", "BIDMC02N", "bidmc02"]

    found = catalog._discover_records((bidmc,))

    assert [record for _, record in found] == ["bidmc01", "bidmc02"]


def test_discovery_keeps_numeric_looking_names_of_other_sources(catalog, wfdb_mock, source):
    """Ensure the BIDMC exclusion does not apply to other directories."""
    wfdb_mock.get_record_list.return_value = ["bidmc01n"]

    assert list(catalog._discover_records((source,))) == [("mitdb", "bidmc01n")]


def test_discovery_keeps_the_first_duplicate(catalog, wfdb_mock, source):
    """Ensure a repeated record identifier in one directory is listed once."""
    wfdb_mock.get_record_list.return_value = ["100", "100"]

    assert list(catalog._discover_records((source,))) == [("mitdb", "100")]


def test_discovery_respects_the_record_limit(catalog, wfdb_mock, source):
    """Ensure only the first max_records records of a source are discovered."""
    wfdb_mock.get_record_list.return_value = ["100", "101", "102", "103"]

    found = catalog._discover_records((replace(source, max_records=2),))

    assert list(found) == [("mitdb", "100"), ("mitdb", "101")]


def test_discovery_continues_when_a_directory_cannot_be_listed(catalog, wfdb_mock, source):
    """Ensure a failing directory is skipped and the other sources are still discovered."""
    bidmc = DatasetSourceConfig("bidmc", "BIDMC", "PhysioNet BIDMC recording")
    wfdb_mock.get_record_list.side_effect = [OSError("offline"), ["bidmc01"]]

    found = catalog._discover_records((source, bidmc))

    assert list(found) == [("bidmc", "bidmc01")]


def test_discovery_skips_a_directory_without_records(catalog, wfdb_mock, source):
    """Ensure a directory returning no records produces no entries."""
    wfdb_mock.get_record_list.return_value = []

    assert catalog._discover_records((source,)) == {}


def test_discovery_does_not_hide_unexpected_errors(catalog, wfdb_mock, source):
    """Ensure errors that are not read failures reach the caller."""
    wfdb_mock.get_record_list.side_effect = KeyError("bug")

    with pytest.raises(KeyError):
        catalog._discover_records((source,))

#endregion

#region Header Reading Tests

def test_read_header_maps_the_wfdb_header(entry, wfdb_mock, make_header, domain_record):
    """Ensure the WFDB header is converted to a domain record with clean signals."""
    wfdb_mock.rdheader.return_value = make_header(
        sig_name=[" MLII,", "V1"], units=["mV", None], fs=360, sig_len=650000
    )

    record = WfdbDatasetCatalog._read_header(entry)

    assert record == replace(
        domain_record,
        signals=(SignalInfo(code="MLII", unit="mV"), SignalInfo(code="V1", unit="")),
    )
    wfdb_mock.rdheader.assert_called_once_with("100", pn_dir="mitdb")


def test_read_header_without_signal_names_gives_no_signals(entry, wfdb_mock, make_header):
    """Ensure a header without signal names is converted with an empty signal tuple."""
    wfdb_mock.rdheader.return_value = make_header(sig_name=None, units=None)

    assert WfdbDatasetCatalog._read_header(entry).signals == ()


def test_read_header_wraps_wfdb_read_errors(entry, wfdb_mock):
    """Ensure read failures become an unreadable-dataset error keeping the original cause."""
    for error in (OSError("io"), ValueError("bad"), RuntimeError("boom")):
        wfdb_mock.rdheader.side_effect = error

        with pytest.raises(DatasetUnreadableError, match="Header of record 100 unreadable") as info:
            WfdbDatasetCatalog._read_header(entry)

        assert info.value.__cause__ is error


def test_read_header_does_not_hide_unexpected_errors(entry, wfdb_mock):
    """Ensure errors that are not read failures reach the caller."""
    wfdb_mock.rdheader.side_effect = KeyError("bug")

    with pytest.raises(KeyError):
        WfdbDatasetCatalog._read_header(entry)

#endregion

#region Catalog Row Mapping Tests

def test_to_catalog_row_maps_the_repository_payload(entry, domain_record):
    """Ensure the upsert payload carries directory, record data and signals as dictionaries."""
    assert WfdbDatasetCatalog._to_catalog_row(entry, domain_record) == {
        "dataset_code": "mitdb",
        "dataset_name": "MIT-BIH Arrhythmia",
        "record_id": "100",
        "title": "MIT-BIH Arrhythmia record 100",
        "description": "PhysioNet MIT-BIH recording (100).",
        "sample_rate_hz": 360.0,
        "sample_count": 650000,
        "annotations": "WFDB annotations",
        "signals": [{"code": "MLII", "unit": "mV"}],
    }

#endregion

#region Seeding Tests

def test_seed_upserts_the_rows_and_commits(catalog, session, seed_repo, upserted_batches, wfdb_mock):
    """Ensure discovered records are upserted, committed, and the stored count is returned."""
    count = catalog.seed_from_physionet()

    assert count == 2
    rows = upserted_batches[0]
    assert {row["record_id"] for row in rows} == {"100", "101"}
    assert all(row["dataset_code"] == "mitdb" for row in rows)
    session.commit.assert_called_once_with()
    session.rollback.assert_not_called()
    wfdb_mock.get_record_list.assert_called_once_with("mitdb")


def test_seed_reads_every_header_from_its_directory(catalog, seed_repo, wfdb_mock):
    """Ensure each discovered record has its header read from its own directory."""
    catalog.seed_from_physionet()

    assert len(wfdb_mock.rdheader.call_args_list) == 2
    wfdb_mock.rdheader.assert_has_calls(
        [call("100", pn_dir="mitdb"), call("101", pn_dir="mitdb")],
        any_order=True,
    )


def test_seed_skips_already_existing_records(
    catalog, session, seed_repo, upserted_batches, wfdb_mock, make_row
):
    """Ensure records already present in the catalog are skipped without reading headers."""
    wfdb_mock.get_record_list.return_value = ["100", "101", "102"]
    seed_repo.list_all.return_value = [make_row(record_id="100", dataset_code="mitdb")]
    on_progress = Mock()

    count = catalog.seed_from_physionet(on_progress=on_progress)

    assert count == 2
    assert len(wfdb_mock.rdheader.call_args_list) == 2
    wfdb_mock.rdheader.assert_has_calls(
        [call("101", pn_dir="mitdb"), call("102", pn_dir="mitdb")],
        any_order=True,
    )
    rows = upserted_batches[0]
    assert {row["record_id"] for row in rows} == {"101", "102"}
    assert on_progress.call_args_list[-1] == call(
        current_source=None, processed=3, total=3, seeded_count=2, skipped_count=1
    )


def test_seed_flushes_in_batches_and_commits_per_batch(
    session, source, seed_repo, upserted_batches, wfdb_mock, make_header
):
    """Ensure records are persisted and committed in chunks of batch_size."""
    wfdb_mock.get_record_list.return_value = ["100", "101", "102"]
    wfdb_mock.rdheader.return_value = make_header()
    catalog = WfdbDatasetCatalog(session, sources=(source,), batch_size=2)

    count = catalog.seed_from_physionet()

    assert count == 3
    assert len(upserted_batches) == 2
    assert len(upserted_batches[0]) == 2
    assert len(upserted_batches[1]) == 1
    all_ids = {row["record_id"] for batch in upserted_batches for row in batch}
    assert all_ids == {"100", "101", "102"}
    assert session.commit.call_count == 2


def test_seed_without_commit_leaves_the_transaction_to_the_caller(catalog, session, seed_repo):
    """Ensure commit=False neither commits nor rolls back."""
    catalog.seed_from_physionet(commit=False)

    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_seed_rolls_back_and_reraises_on_a_storage_error(catalog, session, seed_repo):
    """Ensure a failing upsert rolls the transaction back and propagates."""
    seed_repo.upsert_many.side_effect = RuntimeError("db down")

    with pytest.raises(RuntimeError, match="db down"):
        catalog.seed_from_physionet()

    session.rollback.assert_called_once_with()
    session.commit.assert_not_called()


def test_seed_without_commit_does_not_roll_back_on_error(catalog, session, seed_repo):
    """Ensure commit=False leaves the rollback decision to the caller."""
    seed_repo.upsert_many.side_effect = RuntimeError("db down")

    with pytest.raises(RuntimeError):
        catalog.seed_from_physionet(commit=False)

    session.rollback.assert_not_called()


def test_seed_closes_the_factory_session(session, source, seed_repo):
    """Ensure a session opened from the factory is closed after seeding."""
    catalog = WfdbDatasetCatalog(
        sources=(source,), session_factory=Mock(return_value=session)
    )

    catalog.seed_from_physionet()

    session.close.assert_called_once_with()


def test_seed_skips_unreadable_records(
    session, source, repo, upserted_batches, wfdb_mock, make_header
):
    """Ensure a record with an unreadable header is skipped and counted."""
    wfdb_mock.get_record_list.return_value = ["100", "101"]

    def read_side_effect(record, pn_dir=None):
        if record == "100":
            raise OSError("bad")
        return make_header()

    wfdb_mock.rdheader.side_effect = read_side_effect
    catalog = WfdbDatasetCatalog(session, sources=(source,), max_workers=1)
    on_progress = Mock()

    count = catalog.seed_from_physionet(on_progress=on_progress)

    assert count == 1
    rows = upserted_batches[0]
    assert [row["record_id"] for row in rows] == ["101"]
    assert on_progress.call_args_list[-1] == call(
        current_source=None, processed=2, total=2, seeded_count=1, skipped_count=1
    )


def test_seed_aborts_on_an_unexpected_header_error(catalog, seed_repo, wfdb_mock):
    """Ensure an error that is not a read failure stops the seed before any write."""
    wfdb_mock.rdheader.side_effect = KeyError("bug")

    with pytest.raises(KeyError):
        catalog.seed_from_physionet()

    seed_repo.upsert_many.assert_not_called()


def test_seed_reports_progress_for_every_record(session, source, seed_repo):
    """Ensure progress is reported at the start, after each record, and at the end."""
    catalog = WfdbDatasetCatalog(session, sources=(source,), max_workers=1)
    on_progress = Mock()

    catalog.seed_from_physionet(on_progress=on_progress)

    assert on_progress.call_args_list == [
        call(current_source="mitdb", processed=0, total=2, seeded_count=0, skipped_count=0),
        call(current_source="mitdb", processed=1, total=2, seeded_count=1, skipped_count=0),
        call(current_source="mitdb", processed=2, total=2, seeded_count=2, skipped_count=0),
        call(current_source=None, processed=2, total=2, seeded_count=2, skipped_count=0),
    ]


def test_seed_final_progress_uses_the_stored_count(catalog, seed_repo, upserted_batches):
    """Ensure the last progress report carries the count returned by the repository."""
    def return_five(rows):
        upserted_batches.append([dict(row) for row in rows])
        return 5

    seed_repo.upsert_many.side_effect = return_five
    on_progress = Mock()

    catalog.seed_from_physionet(on_progress=on_progress)

    assert on_progress.call_args_list[-1].kwargs["seeded_count"] == 5


def test_seed_with_explicit_sources_ignores_the_configured_ones(catalog, seed_repo, wfdb_mock):
    """Ensure sources passed to the call replace the configured ones."""
    bidmc = DatasetSourceConfig("bidmc", "BIDMC", "PhysioNet BIDMC recording")

    catalog.seed_from_physionet((bidmc,))

    wfdb_mock.get_record_list.assert_called_once_with("bidmc")


def test_seed_without_sources_stores_nothing(catalog, repo, wfdb_mock):
    """Ensure an empty source list skips upsert and reports a zero-total run."""
    on_progress = Mock()

    count = catalog.seed_from_physionet(sources=(), on_progress=on_progress)

    assert count == 0
    repo.upsert_many.assert_not_called()
    wfdb_mock.get_record_list.assert_not_called()
    assert on_progress.call_args_list == [
        call(current_source=None, processed=0, total=0, seeded_count=0, skipped_count=0),
        call(current_source=None, processed=0, total=0, seeded_count=0, skipped_count=0),
    ]

#endregion