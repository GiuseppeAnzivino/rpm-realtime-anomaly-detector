"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for CatalogUpsertRow and to_catalog_upsert_row.
    Responsibility: Verifies domain-to-DTO mapping, dictionary conversion, defensive
    signal copying, and DTO immutability.
    Independence: Pure unit tests; no database or external fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import dataclasses

# Third party
import pytest

# Business layer
from business.models import DatasetRecord, SignalInfo

# Data layer DTO
from business.dto import CatalogUpsertRow, to_catalog_upsert_row

# endregion

# region Fixtures


@pytest.fixture(name="domain_record")
def fixture_domain_record() -> DatasetRecord:
    """Provide a sample DatasetRecord for mapping tests."""
    return DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH Arrhythmia record 100",
        description="PhysioNet MIT-BIH Arrhythmia recording (100).",
        signals=(
            SignalInfo(code="MLII", unit="mV"),
            SignalInfo(code="V5", unit="mV"),
        ),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="atr",
    )


# endregion

# region Mapping & Serialization Tests


def test_to_catalog_upsert_row_maps_domain_record(domain_record: DatasetRecord):
    """Verify to_catalog_upsert_row maps metadata and signals into a CatalogUpsertRow."""
    dto = to_catalog_upsert_row("mitdb", domain_record)

    assert isinstance(dto, CatalogUpsertRow)
    assert dto.dataset_code == "mitdb"
    assert dto.dataset_name == "MIT-BIH Arrhythmia"
    assert dto.record_id == "100"
    assert dto.title == "MIT-BIH Arrhythmia record 100"
    assert dto.description == "PhysioNet MIT-BIH Arrhythmia recording (100)."
    assert dto.sample_rate_hz == 360.0
    assert dto.sample_count == 650000
    assert dto.annotations == "atr"
    assert dto.signals == (
        {"code": "MLII", "unit": "mV"},
        {"code": "V5", "unit": "mV"},
    )


def test_to_catalog_upsert_row_handles_empty_signals_and_none_annotations():
    """Verify mapping preserves empty signal tuples and None annotations."""
    record = DatasetRecord(
        record="200",
        dataset_source="BIDMC PPG and Respiration",
        title="BIDMC record 200",
        description="BIDMC recording (200).",
        signals=(),
        sample_rate_hz=125.0,
        sample_count=60000,
        annotations=None,
    )

    dto = to_catalog_upsert_row("bidmc", record)

    assert dto.signals == ()
    assert dto.annotations is None


def test_as_dict_returns_copy_isolated_from_dto_mutation(domain_record: DatasetRecord):
    """Verify as_dict builds a fresh payload whose mutation does not affect the DTO."""
    dto = to_catalog_upsert_row("mitdb", domain_record)

    payload = dto.as_dict()
    assert payload == {
        "dataset_code": "mitdb",
        "dataset_name": "MIT-BIH Arrhythmia",
        "record_id": "100",
        "title": "MIT-BIH Arrhythmia record 100",
        "description": "PhysioNet MIT-BIH Arrhythmia recording (100).",
        "sample_rate_hz": 360.0,
        "sample_count": 650000,
        "annotations": "atr",
        "signals": [
            {"code": "MLII", "unit": "mV"},
            {"code": "V5", "unit": "mV"},
        ],
    }

    payload["signals"][0]["code"] = "MUTATED"
    payload["signals"].clear()

    assert dto.signals[0]["code"] == "MLII"
    assert len(dto.signals) == 2


# endregion

# region Immutability Tests


def test_catalog_upsert_row_is_immutable(domain_record: DatasetRecord):
    """Verify CatalogUpsertRow cannot be mutated after creation."""
    dto = to_catalog_upsert_row("mitdb", domain_record)

    with pytest.raises(dataclasses.FrozenInstanceError):
        dto.dataset_code = "other"


# endregion