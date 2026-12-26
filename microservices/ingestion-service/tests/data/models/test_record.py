"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for the catalog record model in the ingestion service.
    Responsibility: Checks metadata storage, timestamp generation, uniqueness per dataset/record, and channel persistence.
    Independence: Runs against an ephemeral SQLite session without external network calls.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timedelta, timezone

# Third party
import pytest
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError

# Data layer
from data.models import DatasetCatalogRecord

#endregion

#region Fixtures & Builders

@pytest.fixture
def fixture_make_catalog_record():
    """Build a DatasetCatalogRecord instance with overrideable attributes."""

    def _builder(**overrides) -> DatasetCatalogRecord:
        attributes = {
            "dataset_code": "mitdb",
            "dataset_name": "MIT-BIH Arrhythmia Database",
            "record_id": "100",
            "sample_rate_hz": 360,
            "sample_count": 650000,
            "signals": ["MLII", "V5"],
        }
        attributes.update(overrides)
        return DatasetCatalogRecord(**attributes)

    return _builder

#endregion

#region Field & Timestamp Behavior

def test_catalog_entry_keeps_supplied_values(fixture_make_catalog_record):
    """Ensure constructor arguments are preserved on the model instance."""
    entry = fixture_make_catalog_record(
        dataset_code="bidmc",
        dataset_name="BIDMC PPG and Respiration Dataset",
        record_id="bidmc01",
        sample_rate_hz=125,
        sample_count=60001,
        signals=["PLETH", "RESP", "ECG"],
    )

    assert entry.dataset_code == "bidmc"
    assert entry.dataset_name == "BIDMC PPG and Respiration Dataset"
    assert entry.record_id == "bidmc01"
    assert entry.sample_rate_hz == 125
    assert entry.sample_count == 60001
    assert entry.signals == ["PLETH", "RESP", "ECG"]


def test_discovered_at_defaults_near_current_utc_time(session, fixture_make_catalog_record):
    """Ensure discovered_at is populated automatically when persisted."""
    start = datetime.now(timezone.utc) - timedelta(seconds=1)
    entry = fixture_make_catalog_record(record_id="102")
    session.add(entry)
    session.commit()
    end = datetime.now(timezone.utc) + timedelta(seconds=1)

    assert entry.id is not None
    assert entry.discovered_at is not None

    timestamp = entry.discovered_at
    # SQLite returns naive datetimes; normalize before comparing against UTC bounds
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    assert start <= timestamp <= end

#endregion

#region Constraints & Persistence

@pytest.mark.parametrize(
    "field_name",
    [
        "dataset_code",
        "dataset_name",
        "record_id",
        "sample_rate_hz",
        "sample_count",
    ],
)
def test_missing_mandatory_field_raises_integrity_error(
    session,
    fixture_make_catalog_record,
    field_name,
):
    """Verify null values are rejected for mandatory catalog columns."""
    invalid_entry = fixture_make_catalog_record(**{field_name: None})
    session.add(invalid_entry)

    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_signals_column_is_not_nullable_at_schema_and_db_level(session):
    """Verify signals metadata constraint and JSON null serialization behavior."""
    table = DatasetCatalogRecord.__table__
    assert table.c.signals.nullable is False

    # SQLAlchemy JSON defaults to none_as_null=False, so None is encoded as JSON "null"
    session.execute(
        insert(DatasetCatalogRecord).values(
            dataset_code="mitdb",
            dataset_name="MIT-BIH Arrhythmia Database",
            record_id="103",
            sample_rate_hz=360,
            sample_count=650000,
            signals=None,
        )
    )
    session.commit()

    stored = session.scalar(
        select(DatasetCatalogRecord).where(DatasetCatalogRecord.record_id == "103")
    )
    assert stored is not None
    assert stored.signals is None


def test_duplicate_record_within_same_dataset_is_rejected(session, fixture_make_catalog_record):
    """Verify (dataset_code, record_id) uniqueness prevents duplicate catalog rows."""
    session.add(fixture_make_catalog_record(dataset_code="mitdb", record_id="108"))
    session.commit()

    session.add(fixture_make_catalog_record(dataset_code="mitdb", record_id="108"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_identical_record_id_can_exist_in_another_dataset(session, fixture_make_catalog_record):
    """Verify uniqueness is scoped per dataset rather than globally on record_id."""
    session.add(fixture_make_catalog_record(dataset_code="mitdb", record_id="01"))
    session.add(fixture_make_catalog_record(dataset_code="bidmc", record_id="01"))
    session.commit()

    rows = session.scalars(select(DatasetCatalogRecord)).all()
    assert len(rows) == 2


def test_catalog_record_supports_empty_signals_list(session, fixture_make_catalog_record):
    """Ensure an empty channel list persists cleanly without colliding with NULL."""
    entry = fixture_make_catalog_record(record_id="109", signals=[])
    session.add(entry)
    session.commit()
    session.expunge_all()

    reloaded = session.scalar(
        select(DatasetCatalogRecord).where(DatasetCatalogRecord.record_id == "109")
    )
    assert reloaded is not None
    assert reloaded.signals == []


def test_signal_channels_survive_reload_from_session(session, fixture_make_catalog_record):
    """Verify channel metadata round-trips cleanly after clearing session cache."""
    entry = fixture_make_catalog_record(record_id="200", signals=["MLII", "V1"])
    session.add(entry)
    session.commit()
    record_pk = entry.id
    session.expunge_all()

    reloaded = session.scalar(
        select(DatasetCatalogRecord).where(DatasetCatalogRecord.id == record_pk)
    )
    assert reloaded is not None
    assert reloaded.signals == ["MLII", "V1"]

#endregion