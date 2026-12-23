"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for the catalog repository in the ingestion service.
    Responsibility: Verifies listing, lookup by dataset/record or record_id, existing key lookup, and upsert behavior for catalog metadata.
    Independence: Query tests run against an ephemeral SQLite session; upsert tests verify PostgreSQL compilation and error wrapping without external DB calls.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from datetime import datetime, timezone
from unittest.mock import MagicMock

# Third party
import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

# Data layer
from data.models import DatasetCatalogRecord
from data.repositories import CatalogRepository

# Exceptions
from exceptions import DataLayerError

# endregion

# region Fixtures


@pytest.fixture(name="fixture_catalog_payload")
def fixture_catalog_payload():
    """Return a factory for valid catalog record dictionaries."""

    def fixture_build_payload(
        *,
        dataset_code: str = "mitdb",
        dataset_name: str = "MIT-BIH Arrhythmia Database",
        record_id: str = "100",
        sample_rate_hz: int = 360,
        sample_count: int = 650000,
        signals: list[str] | None = None,
        discovered_at: datetime | None = None,
    ) -> dict:
        payload = {
            "dataset_code": dataset_code,
            "dataset_name": dataset_name,
            "record_id": record_id,
            "sample_rate_hz": sample_rate_hz,
            "sample_count": sample_count,
            "signals": signals if signals is not None else ["MLII", "V5"],
        }
        if discovered_at is not None:
            payload["discovered_at"] = discovered_at
        return payload

    return fixture_build_payload


@pytest.fixture(name="fixture_catalog_record")
def fixture_catalog_record():
    """Return a factory for DatasetCatalogRecord ORM instances."""

    def fixture_build_record(payload: dict) -> DatasetCatalogRecord:
        return DatasetCatalogRecord(
            dataset_code=payload["dataset_code"],
            dataset_name=payload["dataset_name"],
            record_id=payload["record_id"],
            sample_rate_hz=payload["sample_rate_hz"],
            sample_count=payload["sample_count"],
            signals=payload["signals"],
            discovered_at=payload.get("discovered_at", datetime.now(timezone.utc)),
        )

    return fixture_build_record


# endregion

# region Query Tests


def test_list_existing_keys_returns_dataset_and_record_pairs(
    session,
    catalog_repository,
    fixture_catalog_payload,
    fixture_catalog_record,
):
    """Verify lightweight key lookup returns all persisted (dataset_code, record_id) pairs."""
    session.add_all(
        [
            fixture_catalog_record(fixture_catalog_payload(dataset_code="mitdb", record_id="100")),
            fixture_catalog_record(
                fixture_catalog_payload(
                    dataset_code="bidmc",
                    dataset_name="BIDMC PPG and Respiration Dataset",
                    record_id="bidmc01",
                    sample_rate_hz=125,
                    sample_count=60001,
                    signals=["PLETH"],
                )
            ),
        ]
    )
    session.flush()

    keys = set(catalog_repository.list_existing_keys())

    assert keys == {("mitdb", "100"), ("bidmc", "bidmc01")}


def test_list_by_dataset_returns_only_matching_records_sorted(
    session,
    catalog_repository,
    fixture_catalog_payload,
    fixture_catalog_record,
):
    """Verify filtering by dataset_code and ordering by record_id."""
    session.add_all(
        [
            fixture_catalog_record(fixture_catalog_payload(dataset_code="mitdb", record_id="105")),
            fixture_catalog_record(fixture_catalog_payload(dataset_code="mitdb", record_id="100")),
            fixture_catalog_record(
                fixture_catalog_payload(
                    dataset_code="bidmc",
                    dataset_name="BIDMC PPG and Respiration Dataset",
                    record_id="bidmc01",
                    sample_rate_hz=125,
                    sample_count=60001,
                    signals=["PLETH", "RESP"],
                )
            ),
        ]
    )
    session.flush()

    mitdb_records = catalog_repository.list_by_dataset("mitdb")

    assert [r.record_id for r in mitdb_records] == ["100", "105"]
    assert all(r.dataset_code == "mitdb" for r in mitdb_records)


def test_list_all_orders_by_dataset_then_record_id(
    session,
    catalog_repository,
    fixture_catalog_payload,
    fixture_catalog_record,
):
    """Verify full catalog listing orders deterministically across datasets."""
    session.add_all(
        [
            fixture_catalog_record(fixture_catalog_payload(dataset_code="mitdb", record_id="100")),
            fixture_catalog_record(
                fixture_catalog_payload(
                    dataset_code="bidmc",
                    dataset_name="BIDMC PPG and Respiration Dataset",
                    record_id="bidmc02",
                    sample_rate_hz=125,
                    sample_count=60001,
                    signals=["PLETH"],
                )
            ),
            fixture_catalog_record(
                fixture_catalog_payload(
                    dataset_code="bidmc",
                    dataset_name="BIDMC PPG and Respiration Dataset",
                    record_id="bidmc01",
                    sample_rate_hz=125,
                    sample_count=60001,
                    signals=["PLETH"],
                )
            ),
        ]
    )
    session.flush()

    all_records = catalog_repository.list_all()

    assert [(r.dataset_code, r.record_id) for r in all_records] == [
        ("bidmc", "bidmc01"),
        ("bidmc", "bidmc02"),
        ("mitdb", "100"),
    ]


def test_get_by_dataset_and_record_handles_hit_and_miss(
    session,
    catalog_repository,
    fixture_catalog_payload,
    fixture_catalog_record,
):
    """Verify exact lookup returns matching row or None when absent."""
    session.add(fixture_catalog_record(fixture_catalog_payload(dataset_code="mitdb", record_id="100")))
    session.flush()

    found = catalog_repository.get_by_dataset_and_record("mitdb", "100")
    missing = catalog_repository.get_by_dataset_and_record("mitdb", "999")

    assert found is not None
    assert found.record_id == "100"
    assert missing is None


def test_get_by_record_id_handles_hit_miss_and_deterministic_tie_break(
    session,
    catalog_repository,
    fixture_catalog_payload,
    fixture_catalog_record,
):
    """Verify record_id lookup returns None when absent and breaks ties by dataset_code."""
    session.add_all(
        [
            fixture_catalog_record(fixture_catalog_payload(dataset_code="mitdb", record_id="100")),
            fixture_catalog_record(
                fixture_catalog_payload(
                    dataset_code="aami",
                    dataset_name="AAMI ECG",
                    record_id="100",
                )
            ),
        ]
    )
    session.flush()

    found = catalog_repository.get_by_record_id("100")
    missing = catalog_repository.get_by_record_id("999")

    assert found is not None
    assert found.dataset_code == "aami"
    assert found.record_id == "100"
    assert missing is None


# endregion

# region Upsert & Mutation Tests


@pytest.mark.parametrize("empty_rows", [[], ()])
def test_upsert_many_with_empty_input_is_a_no_op(session, catalog_repository, empty_rows):
    """Verify empty batch returns zero and leaves table untouched."""
    processed = catalog_repository.upsert_many(list(empty_rows))

    assert processed == 0
    assert session.scalars(select(DatasetCatalogRecord)).all() == []


def test_upsert_many_compiles_postgresql_on_conflict_do_update(fixture_catalog_payload):
    """Verify upsert_many compiles PostgreSQL ON CONFLICT DO UPDATE and flushes."""
    executed_statements = []
    mock_session = MagicMock()
    mock_session.execute.side_effect = lambda stmt: executed_statements.append(stmt)

    repo = CatalogRepository(mock_session)
    explicit_ts = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    payload = [
        fixture_catalog_payload(
            record_id="100",
            sample_count=650500,
            signals=["MLII", "V2"],
            discovered_at=explicit_ts,
        )
    ]

    processed = repo.upsert_many(payload)

    assert processed == 1
    assert len(executed_statements) == 1
    compiled = str(executed_statements[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled.upper()
    assert "DO UPDATE" in compiled.upper()
    mock_session.flush.assert_called_once()


@pytest.mark.parametrize("db_error", [IntegrityError("dup", {}, None), SQLAlchemyError("db down")])
def test_upsert_many_wraps_db_errors_as_data_layer_error(
    fixture_catalog_payload,
    db_error,
):
    """Verify upsert_many raises DataLayerError on SQLAlchemy failures without rolling back."""
    mock_session = MagicMock()
    mock_session.execute.side_effect = db_error

    repo = CatalogRepository(mock_session)
    payload = [fixture_catalog_payload(record_id="100")]

    with pytest.raises(DataLayerError) as raised:
        repo.upsert_many(payload)

    assert raised.value.__cause__ is db_error
    mock_session.rollback.assert_not_called()


# endregion