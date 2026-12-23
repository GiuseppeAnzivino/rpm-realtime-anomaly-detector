"""BUSINESS LAYER (CATALOG DTO)
    Description: Data transfer objects and mapping helpers for catalog upsert and domain conversions.
    Responsibility: Defines CatalogUpsertRow and maps between domain records, DTOs, and catalog rows.
    Independence: Depends on business models, typing primitives, and type-only catalog ORM definitions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

# Business layer
from business.models import DatasetRecord, SignalInfo

if TYPE_CHECKING:
    from data.models import DatasetCatalogRecord

# endregion

# region DTO


@dataclass(frozen=True, slots=True)
class CatalogUpsertRow:
    """Payload row ready for catalog repository upsert operations."""

    dataset_code: str
    dataset_name: str
    record_id: str
    title: str
    description: str
    sample_rate_hz: float
    sample_count: int
    annotations: str | None
    signals: tuple[dict[str, str], ...]

    def as_dict(self) -> dict[str, Any]:
        """Convert the DTO into a dictionary payload for upsert operations.

        Returns:
            Dictionary representation with copied signal entries.
        """
        return {
            "dataset_code": self.dataset_code,
            "dataset_name": self.dataset_name,
            "record_id": self.record_id,
            "title": self.title,
            "description": self.description,
            "sample_rate_hz": self.sample_rate_hz,
            "sample_count": self.sample_count,
            "annotations": self.annotations,
            "signals": [dict(sig) for sig in self.signals],
        }


# endregion

# region Mapper


def to_catalog_upsert_row(
    dataset_code: str,
    domain_record: DatasetRecord,
) -> CatalogUpsertRow:
    """Map a dataset code and domain record into a CatalogUpsertRow DTO.

    Args:
        dataset_code: Source directory or dataset identifier (e.g. `pn_dir`).
        domain_record: Domain record containing metadata and signal definitions.

    Returns:
        Immutable CatalogUpsertRow DTO ready for persistence mapping.
    """
    signals = tuple(
        {"code": sig.code, "unit": sig.unit}
        for sig in domain_record.signals
    )
    return CatalogUpsertRow(
        dataset_code=dataset_code,
        dataset_name=domain_record.dataset_source,
        record_id=domain_record.record,
        title=domain_record.title,
        description=domain_record.description,
        sample_rate_hz=domain_record.sample_rate_hz,
        sample_count=domain_record.sample_count,
        annotations=domain_record.annotations,
        signals=signals,
    )


def to_domain_record(row: DatasetCatalogRecord) -> DatasetRecord:
    """Convert a persisted catalog ORM row into a domain DatasetRecord.

    Args:
        row: ORM entity loaded from the catalog table.

    Returns:
        Corresponding DatasetRecord domain object.
    """
    raw_signals = getattr(row, "signals", ()) or ()
    signals = tuple(
        SignalInfo(
            code=item["code"] if isinstance(item, dict) else item.code,
            unit=item.get("unit", "") if isinstance(item, dict) else item.unit,
        )
        for item in raw_signals
    )
    return DatasetRecord(
        record=row.record_id,
        dataset_source=getattr(row, "dataset_name", None) or row.dataset_code,
        title=getattr(row, "title", None) or f"{row.dataset_code} record {row.record_id}",
        description=getattr(row, "description", None) or "",
        signals=signals,
        sample_rate_hz=float(row.sample_rate_hz),
        sample_count=int(row.sample_count),
        annotations=getattr(row, "annotations", None),
    )


# endregion