"""TEST SUITE (UNIT TESTS)
    Description: Unit and concurrency tests for CatalogSeedService.
    Responsibility: Verifies batch_size validation, concurrent seed locking, existing-key filtering,
    batched DTO upserts, commit/rollback boundaries, progress snapshots, and background start_seed.
    Independence: Uses fake session/client doubles and monkeypatched CatalogRepository; no network required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import threading
from types import SimpleNamespace

# Third party
import pytest
from sqlalchemy.exc import SQLAlchemyError

# Business layer
from business.models import DatasetRecord, SignalInfo
from business.services.catalog_seed_service import CatalogSeedService, SeedProgress

# Data layer
from data.repositories import CatalogRepository

# Integration layer
from integration.models import (
    DatasetSourceConfig,
    DiscoveredRecord,
    HeaderFetchResult,
)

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
        description_prefix="PhysioNet MIT-BIH Arrhythmia recording",
        default_annotations="atr",
    )


@pytest.fixture(name="session_state")
def fixture_session_state():
    """Provide a lightweight fake SQLAlchemy Session tracking calls and state."""
    events: list[str] = []

    class FakeSession:
        def __init__(self) -> None:
            self.closed = False

        def commit(self) -> None:
            events.append("commit")

        def rollback(self) -> None:
            events.append("rollback")

        def close(self) -> None:
            self.closed = True
            events.append("close")

    session = FakeSession()
    return SimpleNamespace(session=session, events=events)


# endregion

# region Validation & Concurrency Tests


@pytest.mark.parametrize("invalid_batch_size", [0, -1, -5])
def test_init_rejects_non_positive_batch_size(
    session_state,
    source_config: DatasetSourceConfig,
    invalid_batch_size: int,
):
    """Verify CatalogSeedService rejects batch_size less than 1."""
    with pytest.raises(ValueError, match="batch_size must be >= 1"):
        CatalogSeedService(
            session_factory=lambda: session_state.session,
            sources=(source_config,),
            batch_size=invalid_batch_size,
        )


def test_seed_catalog_rejects_locked_concurrent_run(
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify seed_catalog raises RuntimeError when _seed_lock is already held."""
    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        sources=(source_config,),
    )
    service._seed_lock.acquire()
    try:
        with pytest.raises(RuntimeError, match="already in progress"):
            service.seed_catalog()
    finally:
        service._seed_lock.release()


def test_get_seed_status_returns_isolated_snapshot(
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify mutating the snapshot from get_seed_status does not alter internal state."""
    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        sources=(source_config,),
    )

    snapshot = service.get_seed_status()
    snapshot.running = True
    snapshot.processed = 999

    fresh = service.get_seed_status()
    assert fresh.running is False
    assert fresh.processed == 0


# endregion

# region Seeding Flow Tests


def test_seed_catalog_filters_existing_skips_errors_and_commits_batches(
    monkeypatch,
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify seed_catalog skips existing keys and unreadable headers, upserts batches, and commits."""
    entry_existing = DiscoveredRecord(
        record="100",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 100",
        description="Desc 100",
        annotations="atr",
    )
    entry_ok = DiscoveredRecord(
        record="101",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Desc 101",
        annotations="atr",
    )
    entry_bad = DiscoveredRecord(
        record="102",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 102",
        description="Desc 102",
        annotations=None,
    )
    record_101 = DatasetRecord(
        record="101",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Desc 101",
        signals=(SignalInfo(code="MLII", unit="mV"),),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="atr",
    )

    fetched_batches: list[list[str]] = []
    upserted_batches: list[list[dict]] = []

    class FakeClient:
        def discover_records(self, _sources):
            return {
                ("mitdb", "100"): entry_existing,
                ("mitdb", "101"): entry_ok,
                ("mitdb", "102"): entry_bad,
            }

        def fetch_headers(self, entries, *, max_workers=None):
            fetched_batches.append([e.record for e in entries])
            results: list[HeaderFetchResult] = []
            for entry in entries:
                if entry.record == "101":
                    results.append(HeaderFetchResult(entry=entry, record=record_101))
                elif entry.record == "102":
                    results.append(
                        HeaderFetchResult(
                            entry=entry,
                            error=DatasetUnreadableError("bad"),
                        )
                    )
            return results

    monkeypatch.setattr(
        CatalogRepository,
        "list_existing_keys",
        lambda _self: [("mitdb", "100")],
    )
    monkeypatch.setattr(
        CatalogRepository,
        "upsert_many",
        lambda _self, rows: upserted_batches.append(rows) or len(rows),
    )

    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        client=FakeClient(),
        sources=(source_config,),
        batch_size=1,
    )

    seeded_count, progress = service.seed_catalog(commit=True)

    assert fetched_batches == [["101"], ["102"]]
    assert seeded_count == 1
    assert len(upserted_batches) == 1
    assert upserted_batches[0][0]["record_id"] == "101"
    assert progress.total == 3
    assert progress.processed == 3
    assert progress.seeded_count == 1
    assert progress.skipped_count == 2
    assert progress.running is False
    assert progress.error is None
    assert "commit" in session_state.events
    assert session_state.events[-1] == "close"
    assert session_state.session.closed is True


def test_seed_catalog_respects_commit_false(
    monkeypatch,
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify seed_catalog does not commit when commit is False."""
    entry_ok = DiscoveredRecord(
        record="101",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Desc 101",
        annotations=None,
    )
    record_101 = DatasetRecord(
        record="101",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Desc 101",
        signals=(),
        sample_rate_hz=360.0,
        sample_count=1000,
        annotations=None,
    )

    class FakeClient:
        def discover_records(self, _sources):
            return {("mitdb", "101"): entry_ok}

        def fetch_headers(self, entries, *, max_workers=None):
            return [HeaderFetchResult(entry=entry_ok, record=record_101)]

    monkeypatch.setattr(CatalogRepository, "list_existing_keys", lambda _self: [])
    monkeypatch.setattr(CatalogRepository, "upsert_many", lambda _self, rows: len(rows))

    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        client=FakeClient(),
        sources=(source_config,),
    )

    seeded_count, _progress = service.seed_catalog(commit=False)

    assert seeded_count == 1
    assert "commit" not in session_state.events
    assert "rollback" not in session_state.events
    assert session_state.session.closed is True


# endregion

# region Failure & Background Tests


def test_seed_catalog_rolls_back_and_records_error_on_upsert_failure(
    monkeypatch,
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify persistence failures roll back, record error in progress, close session, and re-raise."""
    entry_ok = DiscoveredRecord(
        record="101",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Desc 101",
        annotations=None,
    )
    record_101 = DatasetRecord(
        record="101",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 101",
        description="Desc 101",
        signals=(),
        sample_rate_hz=360.0,
        sample_count=1000,
        annotations=None,
    )

    class FakeClient:
        def discover_records(self, _sources):
            return {("mitdb", "101"): entry_ok}

        def fetch_headers(self, entries, *, max_workers=None):
            return [HeaderFetchResult(entry=entry_ok, record=record_101)]

    def test_upsert_many(_self, _rows):
        raise SQLAlchemyError("upsert failed")

    monkeypatch.setattr(CatalogRepository, "list_existing_keys", lambda _self: [])
    monkeypatch.setattr(CatalogRepository, "upsert_many", test_upsert_many)

    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        client=FakeClient(),
        sources=(source_config,),
    )

    with pytest.raises(SQLAlchemyError, match="upsert failed"):
        service.seed_catalog(commit=True)

    status = service.get_seed_status()
    assert status.running is False
    assert status.error is not None
    assert "upsert failed" in status.error
    assert "rollback" in session_state.events
    assert session_state.events[-1] == "close"


def test_start_seed_runs_in_background_and_deduplicates_active_run(
    monkeypatch,
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify start_seed launches a background worker and ignores duplicate calls while running."""
    started = threading.Event()
    release = threading.Event()

    entry = DiscoveredRecord(
        record="100",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 100",
        description="Desc 100",
        annotations="atr",
    )
    record_100 = DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 100",
        description="Desc 100",
        signals=(),
        sample_rate_hz=360.0,
        sample_count=1000,
        annotations="atr",
    )

    class BlockingClient:
        def discover_records(self, _sources):
            started.set()
            release.wait(timeout=2.0)
            return {("mitdb", "100"): entry}

        def fetch_headers(self, entries, *, max_workers=None):
            return [HeaderFetchResult(entry=e, record=record_100) for e in entries]

    monkeypatch.setattr(CatalogRepository, "list_existing_keys", lambda _self: [])
    monkeypatch.setattr(CatalogRepository, "upsert_many", lambda _self, rows: len(rows))

    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        client=BlockingClient(),
        sources=(source_config,),
    )

    first_snapshot = service.start_seed()
    assert first_snapshot.running is True
    assert started.wait(timeout=2.0)

    second_snapshot = service.start_seed()
    assert second_snapshot.running is True
    assert service._seed_thread is not None
    assert service._seed_thread.is_alive()

    release.set()
    service._seed_thread.join(timeout=2.0)

    final_status = service.get_seed_status()
    assert final_status.running is False
    assert final_status.error is None


def test_start_seed_records_error_when_no_records_discovered(
    monkeypatch,
    session_state,
    source_config: DatasetSourceConfig,
):
    """Verify start_seed records RuntimeError in progress when discovery returns empty."""
    class EmptyClient:
        def discover_records(self, _sources):
            return {}

        def fetch_headers(self, entries, *, max_workers=None):
            return []

    monkeypatch.setattr(CatalogRepository, "list_existing_keys", lambda _self: [])

    service = CatalogSeedService(
        session_factory=lambda: session_state.session,
        client=EmptyClient(),
        sources=(source_config,),
    )

    service.start_seed()
    assert service._seed_thread is not None
    service._seed_thread.join(timeout=2.0)

    final_status = service.get_seed_status()
    assert final_status.running is False
    assert final_status.error is not None
    assert "No records discovered" in final_status.error


# endregion
