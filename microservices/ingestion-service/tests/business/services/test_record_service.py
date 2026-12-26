"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for RecordService.
    Responsibility: Verifies catalog listing, single-record retrieval and not-found errors,
    and delegation/fallback of seed operations using the shared DTO mapper.
    Independence: Uses fake repository/seed doubles and monkeypatch; no network or external DB required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from types import SimpleNamespace

# Third party
import pytest

# Business layer
from business.models import DatasetRecord, SignalInfo
from business.services.catalog_seed_service import SeedProgress
from business.services.record_service import RecordService

# Data layer
from data.repositories import CatalogRepository

# Application exceptions
from exceptions import DatasetRecordNotFoundError

# endregion

# region Fixtures


@pytest.fixture(name="repository_stub")
def fixture_repository_stub() -> CatalogRepository:
    """Provide an uninitialized CatalogRepository instance for monkeypatching."""
    return CatalogRepository.__new__(CatalogRepository)


# endregion

# region Query & Mapping Tests


def test_list_records_maps_rows_to_domain_records(
    monkeypatch,
    repository_stub: CatalogRepository,
):
    """Verify list_records converts persisted rows with dict and object signals."""
    rows = [
        SimpleNamespace(
            record_id="100",
            dataset_code="mitdb",
            dataset_name="MIT-BIH Arrhythmia",
            title="Record 100",
            description="ECG 100",
            signals=[{"code": "MLII", "unit": "mV"}, {"code": "V5"}],
            sample_rate_hz=360,
            sample_count=650000,
            annotations="atr",
        ),
        SimpleNamespace(
            record_id="200",
            dataset_code="bidmc",
            dataset_name=None,
            title=None,
            description=None,
            signals=[SimpleNamespace(code="PPG", unit="nu")],
            sample_rate_hz=125.0,
            sample_count=60000,
            annotations=None,
        ),
    ]
    monkeypatch.setattr(repository_stub, "list_all", lambda: rows)

    service = RecordService(repository=repository_stub)
    records = service.list_records()

    assert isinstance(records, tuple)
    assert len(records) == 2

    first, second = records
    assert first == DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 100",
        description="ECG 100",
        signals=(
            SignalInfo(code="MLII", unit="mV"),
            SignalInfo(code="V5", unit=""),
        ),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="atr",
    )
    assert second == DatasetRecord(
        record="200",
        dataset_source="bidmc",
        title="bidmc record 200",
        description="",
        signals=(SignalInfo(code="PPG", unit="nu"),),
        sample_rate_hz=125.0,
        sample_count=60000,
        annotations=None,
    )


def test_get_record_returns_domain_record_when_present(
    monkeypatch,
    repository_stub: CatalogRepository,
):
    """Verify get_record returns a mapped DatasetRecord for an existing identifier."""
    row = SimpleNamespace(
        record_id="100",
        dataset_code="mitdb",
        dataset_name="MIT-BIH Arrhythmia",
        title="Record 100",
        description="ECG 100",
        signals=(),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="atr",
    )
    monkeypatch.setattr(repository_stub, "get_by_record_id", lambda _rec: row)

    service = RecordService(repository=repository_stub)
    record = service.get_record("100")

    assert record.record == "100"
    assert record.dataset_source == "MIT-BIH Arrhythmia"
    assert record.signals == ()


def test_get_record_raises_not_found_when_missing(
    monkeypatch,
    repository_stub: CatalogRepository,
):
    """Verify get_record raises DatasetRecordNotFoundError when the record does not exist."""
    monkeypatch.setattr(repository_stub, "get_by_record_id", lambda _rec: None)

    service = RecordService(repository=repository_stub)

    with pytest.raises(DatasetRecordNotFoundError, match="Record 999 is not in the catalog"):
        service.get_record("999")


# endregion

# region Seed Delegation Tests


def test_seed_methods_return_unconfigured_progress_when_seed_service_is_none(
    repository_stub: CatalogRepository,
):
    """Verify start_seed and get_seed_status report unconfigured state without a seed service."""
    service = RecordService(repository=repository_stub, seed_service=None)

    start_status = service.start_seed()
    poll_status = service.get_seed_status()

    assert start_status == SeedProgress(running=False, error="Seed operation is not configured.")
    assert poll_status == SeedProgress(running=False, error="Seed operation is not configured.")


def test_seed_methods_delegate_to_seed_service(repository_stub: CatalogRepository):
    """Verify start_seed and get_seed_status forward arguments and return snapshots."""
    captured: dict[str, object] = {}
    expected_start = SeedProgress(current_source="mitdb", running=True)
    expected_status = SeedProgress(current_source="mitdb", processed=5, total=10, running=True)

    class FakeSeedService:
        def start_seed(self, sources=None, *, commit=True, batch_size=None, max_workers=None):
            captured["sources"] = sources
            captured["commit"] = commit
            captured["batch_size"] = batch_size
            captured["max_workers"] = max_workers
            return expected_start

        def get_seed_status(self):
            return expected_status

    service = RecordService(repository=repository_stub, seed_service=FakeSeedService())
    sources = ("mitdb",)

    assert service.start_seed(sources, commit=False, batch_size=10, max_workers=4) is expected_start
    assert captured == {
        "sources": sources,
        "commit": False,
        "batch_size": 10,
        "max_workers": 4,
    }
    assert service.get_seed_status() is expected_status


# endregion