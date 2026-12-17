"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for the catalog repository in the ingestion service.
    Responsibility: Verifies listing, lookup by dataset and record identifier, existing key lookup, and upsert behavior for catalog metadata.
    Independence: Runs against an ephemeral SQLite session without external network calls.
"""

from __future__ import annotations

#region Imports

import pytest
from sqlalchemy import select

from data.models import DatasetCatalogRecord
from data.repositories import CatalogRepository

#endregion

#region Fixtures

@pytest.fixture
def fixture_catalog_payload():
    """Return a factory for valid catalog record dictionaries."""

    def _build(
        *,
        dataset_code: str = "mitdb",
        dataset_name: str = "MIT-BIH Arrhythmia Database",
        record_id: str = "100",
        sample_rate_hz: int = 360,
        sample_count: int = 650000,
        signals: list[str] | None = None,
    ) -> dict:
        return {
            "dataset_code": dataset_code,
            "dataset_name": dataset_name,
            "record_id": record_id,
            "sample_rate_hz": sample_rate_hz,
            "sample_count": sample_count,
            "signals": signals if signals is not None else ["MLII", "V5"],
        }

    return _build

#endregion

#region Query Tests

def test_list_existing_keys_returns_dataset_and_record_pairs(session, fixture_catalog_payload):
    """Verify lightweight key lookup returns all persisted (dataset_code, record_id) pairs."""
    repo = CatalogRepository(session)
    repo.upsert_many([
        fixture_catalog_payload(dataset_code="mitdb", record_id="100"),
        fixture_catalog_payload(
            dataset_code="bidmc",
            dataset_name="BIDMC PPG and Respiration Dataset",
            record_id="bidmc01",
            sample_rate_hz=125,
            sample_count=60001,
            signals=["PLETH"],
        ),
    ])

    keys = set(repo.list_existing_keys())

    assert keys == {("mitdb", "100"), ("bidmc", "bidmc01")}


def test_list_by_dataset_returns_only_matching_records_sorted(session, fixture_catalog_payload):
    """Verify filtering by dataset_code and ordering by record_id."""
    repo = CatalogRepository(session)
    repo.upsert_many([
        fixture_catalog_payload(dataset_code="mitdb", record_id="105"),
        fixture_catalog_payload(dataset_code="mitdb", record_id="100"),
        fixture_catalog_payload(
            dataset_code="bidmc",
            dataset_name="BIDMC PPG and Respiration Dataset",
            record_id="bidmc01",
            sample_rate_hz=125,
            sample_count=60001,
            signals=["PLETH", "RESP"],
        ),
    ])

    mitdb_records = repo.list_by_dataset("mitdb")

    assert [r.record_id for r in mitdb_records] == ["100", "105"]
    assert all(r.dataset_code == "mitdb" for r in mitdb_records)


def test_list_all_orders_by_dataset_then_record_id(session, fixture_catalog_payload):
    """Verify full catalog listing orders deterministically across datasets."""
    repo = CatalogRepository(session)
    repo.upsert_many([
        fixture_catalog_payload(dataset_code="mitdb", record_id="100"),
        fixture_catalog_payload(
            dataset_code="bidmc",
            dataset_name="BIDMC PPG and Respiration Dataset",
            record_id="bidmc02",
            sample_rate_hz=125,
            sample_count=60001,
            signals=["PLETH"],
        ),
        fixture_catalog_payload(
            dataset_code="bidmc",
            dataset_name="BIDMC PPG and Respiration Dataset",
            record_id="bidmc01",
            sample_rate_hz=125,
            sample_count=60001,
            signals=["PLETH"],
        ),
    ])

    all_records = repo.list_all()

    assert [(r.dataset_code, r.record_id) for r in all_records] == [
        ("bidmc", "bidmc01"),
        ("bidmc", "bidmc02"),
        ("mitdb", "100"),
    ]


def test_get_by_dataset_and_record_handles_hit_and_miss(session, fixture_catalog_payload):
    """Verify exact lookup returns matching row or None when absent."""
    repo = CatalogRepository(session)
    repo.upsert_many([fixture_catalog_payload(dataset_code="mitdb", record_id="100")])

    found = repo.get_by_dataset_and_record("mitdb", "100")
    missing = repo.get_by_dataset_and_record("mitdb", "999")

    assert found is not None
    assert found.record_id == "100"
    assert missing is None

#endregion

#region Upsert & Mutation Tests

def test_upsert_many_updates_existing_record_without_duplicating(session, fixture_catalog_payload):
    """Verify re-upserting an existing (dataset_code, record_id) updates metadata in place."""
    repo = CatalogRepository(session)
    repo.upsert_many([fixture_catalog_payload(record_id="100", sample_count=650000, signals=["MLII", "V5"])])
    repo.upsert_many([fixture_catalog_payload(record_id="100", sample_count=650500, signals=["MLII", "V2"])])

    rows = session.scalars(select(DatasetCatalogRecord)).all()
    assert len(rows) == 1
    assert rows[0].sample_count == 650500
    assert rows[0].signals == ["MLII", "V2"]


@pytest.mark.parametrize("empty_rows", [[], ()])
def test_upsert_many_with_empty_input_is_a_no_op(session, empty_rows):
    """Verify empty batch returns zero and leaves table untouched."""
    repo = CatalogRepository(session)

    processed = repo.upsert_many(list(empty_rows))

    assert processed == 0
    assert session.scalars(select(DatasetCatalogRecord)).all() == []

#endregion