"""BUSINESS LAYER (DATASET CATALOG INTERFACE)
    Description: Interface of the catalog of dataset records supported by the system.
    Responsibility: Defines what the business layer needs from a catalog, so that tests use a fake one and the real one reads the WFDB files.
    Independence: Only a Protocol; implementations satisfy it structurally and do not import it.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from typing import Protocol, runtime_checkable

# Business layer
from business.models.dataset import DatasetRecord

#endregion

#region Interface

@runtime_checkable
class DatasetCatalog(Protocol):
    """Fixed list of dataset records supported by the system."""

    def list_records(self) -> tuple[DatasetRecord, ...]:
        """Return every record supported by the catalog."""
        ...

    def get_record(self, record: str) -> DatasetRecord:
        """Return the metadata of one record.

        Args:
            record: Record identifier, e.g. "100".

        Returns:
            The record metadata.

        Raises:
            DatasetRecordNotFoundError: If the record is not in the catalog.
            DatasetUnreadableError: If the record file cannot be read.
        """
        ...

#endregion