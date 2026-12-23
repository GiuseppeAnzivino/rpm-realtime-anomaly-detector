"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for PhysioNet source models and discovery helpers.
    Responsibility: Verifies DatasetSourceConfig validation, BIDMC exclusion rules,
    is_excluded_record filtering, immutability, and DEFAULT_SOURCES definitions.
    Independence: Pure unit tests; no database, network, or external fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import dataclasses

# Third party
import pytest

# Integration models
from integration.models import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    DiscoveredRecord,
    is_excluded_record,
)

# endregion

# region Config Validation Tests


@pytest.mark.parametrize("invalid_pn_dir", ["", "   ", "\t\n"])
def test_dataset_source_config_rejects_blank_pn_dir(invalid_pn_dir: str):
    """Verify pn_dir cannot be empty or whitespace-only."""
    with pytest.raises(ValueError, match="pn_dir must be a non-empty string"):
        DatasetSourceConfig(
            pn_dir=invalid_pn_dir,
            dataset_source="Test Source",
            description_prefix="Test",
        )


@pytest.mark.parametrize("invalid_max_records", [0, -1, -10])
def test_dataset_source_config_rejects_non_positive_max_records(invalid_max_records: int):
    """Verify max_records must be >= 1 when provided."""
    with pytest.raises(ValueError, match="max_records must be >= 1 when provided"):
        DatasetSourceConfig(
            pn_dir="mitdb",
            dataset_source="MIT-BIH Arrhythmia",
            description_prefix="Record",
            max_records=invalid_max_records,
        )


def test_default_sources_contains_mitdb_and_bidmc():
    """Verify DEFAULT_SOURCES exposes the expected PhysioNet directories."""
    by_dir = {source.pn_dir: source for source in DEFAULT_SOURCES}

    assert set(by_dir.keys()) == {"mitdb", "bidmc"}
    assert by_dir["mitdb"].dataset_source == "MIT-BIH Arrhythmia"
    assert by_dir["bidmc"].dataset_source == "BIDMC PPG and Respiration"


# endregion

# region Exclusion & Helper Tests


@pytest.mark.parametrize("record_id", ["bidmc01n", "BIDMC12N", "  bidmc5n  "])
def test_bidmc_config_excludes_numeric_companion_records(record_id: str):
    """Verify BIDMC numeric companion IDs are excluded regardless of case or whitespace."""
    config = DatasetSourceConfig(
        pn_dir="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        description_prefix="BIDMC",
    )
    assert config.is_excluded_bidmc_record(record_id) is True


@pytest.mark.parametrize("record_id", ["bidmc01", "bidmc01_ext", "100", ""])
def test_bidmc_config_keeps_non_companion_records(record_id: str):
    """Verify non-companion IDs are not excluded by the BIDMC rule."""
    config = DatasetSourceConfig(
        pn_dir="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        description_prefix="BIDMC",
    )
    assert config.is_excluded_bidmc_record(record_id) is False


def test_non_bidmc_config_never_excludes_bidmc_pattern():
    """Verify non-BIDMC sources do not apply BIDMC companion exclusion."""
    config = DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="MIT-BIH",
    )
    assert config.is_excluded_bidmc_record("bidmc01n") is False


@pytest.mark.parametrize("record_id", ["", "   ", "bidmc01n", " BIDMC02N "])
def test_is_excluded_record_filters_blank_and_bidmc_companions(record_id: str):
    """Verify is_excluded_record excludes blank IDs and BIDMC companion records."""
    source = DatasetSourceConfig(
        pn_dir="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        description_prefix="BIDMC",
    )
    assert is_excluded_record(source, record_id) is True


def test_is_excluded_record_allows_valid_mitdb_record():
    """Verify is_excluded_record returns False for valid records in non-BIDMC sources."""
    source = DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="MIT-BIH",
    )
    assert is_excluded_record(source, " 100 ") is False


# endregion

# region Immutability Tests


def test_models_are_immutable():
    """Verify DatasetSourceConfig and DiscoveredRecord cannot be mutated."""
    config = DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="MIT-BIH",
    )
    discovered = DiscoveredRecord(
        record="100",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 100",
        description="MIT-BIH (100).",
        annotations="atr",
    )

    with pytest.raises(dataclasses.FrozenInstanceError):
        config.pn_dir = "bidmc"

    with pytest.raises(dataclasses.FrozenInstanceError):
        discovered.record = "101"


# endregion