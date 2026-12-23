"""INTEGRATION LAYER (PHYSIONET SOURCES)
    Description: Configuration and discovery contracts for PhysioNet dataset directories.
    Responsibility: Defines supported source configs, default sources, BIDMC exclusion rules, and discovered record metadata.
    Independence: Depends only on standard library dataclasses, regex, and typing primitives.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import re
from dataclasses import dataclass

# endregion

# region Constants

_BIDMC_NUMERIC_PATTERN = re.compile(r"^bidmc\d+n$", re.IGNORECASE)

# endregion

# region Models


@dataclass(frozen=True, slots=True)
class DatasetSourceConfig:
    """Configuration of a PhysioNet directory used during catalog seeding."""

    pn_dir: str
    dataset_source: str
    description_prefix: str
    default_annotations: str | None = None
    max_records: int | None = None

    def __post_init__(self) -> None:
        """Validate source configuration invariants."""
        if not self.pn_dir or not self.pn_dir.strip():
            raise ValueError("pn_dir must be a non-empty string")
        if self.max_records is not None and self.max_records < 1:
            raise ValueError("max_records must be >= 1 when provided")

    def is_excluded_bidmc_record(self, record_id: str) -> bool:
        """Return True for BIDMC numeric companion records excluded from the catalog.

        Args:
            record_id: Raw or stripped PhysioNet record identifier.

        Returns:
            True if the record matches an excluded BIDMC numeric companion id, False otherwise.
        """
        if self.pn_dir.strip().lower() != "bidmc":
            return False
        return bool(_BIDMC_NUMERIC_PATTERN.match(record_id.strip()))


@dataclass(frozen=True, slots=True)
class DiscoveredRecord:
    """Record discovered from a PhysioNet directory before header inspection."""

    record: str
    pn_dir: str
    dataset_source: str
    title: str
    description: str
    annotations: str | None


DEFAULT_SOURCES: tuple[DatasetSourceConfig, ...] = (
    DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="PhysioNet MIT-BIH Arrhythmia recording",
        default_annotations="WFDB annotations (when available)",
        max_records=None,
    ),
    DatasetSourceConfig(
        pn_dir="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        description_prefix="PhysioNet BIDMC PPG and Respiration recording",
        default_annotations="Breath annotations / companion numerics",
        max_records=None,
    ),
)

# endregion

# region Helpers


def is_excluded_record(source: DatasetSourceConfig, record_id: str) -> bool:
    """Return True for records excluded by source-specific rules.

    Args:
        source: Dataset source configuration owning the exclusion rules.
        record_id: PhysioNet record identifier to evaluate.

    Returns:
        True if the record is blank or excluded by source rules, False otherwise.
    """
    normalized = record_id.strip()
    if not normalized:
        return True
    return source.is_excluded_bidmc_record(normalized)


# endregion