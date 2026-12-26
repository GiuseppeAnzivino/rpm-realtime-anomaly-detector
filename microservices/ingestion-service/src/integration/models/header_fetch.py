"""INTEGRATION LAYER (HEADER FETCH MODELS)
    Description: Result contracts for concurrent WFDB header retrieval from PhysioNet.
    Responsibility: Represents per-record header fetch outcomes without coupling to transport logic.
    Independence: Depends on integration discovery models, business domain models, and exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import dataclass

# Business layer
from business.models import DatasetRecord

# Integration models
from integration.models.physionet_sources import DiscoveredRecord

# Application exceptions
from exceptions import DatasetUnreadableError

# endregion

# region Models


@dataclass(frozen=True, slots=True)
class HeaderFetchResult:
    """Outcome of reading a single record header from PhysioNet."""

    entry: DiscoveredRecord
    record: DatasetRecord | None = None
    error: DatasetUnreadableError | None = None

    def __post_init__(self) -> None:
        """Enforce mutually exclusive success and error payloads."""
        has_record = self.record is not None
        has_error = self.error is not None
        if has_record and has_error:
            raise ValueError("HeaderFetchResult cannot set both record and error")

    @property
    def ok(self) -> bool:
        """Return True when the header fetch succeeded without an error.

        Returns:
            True if `record` is present and `error` is None, False otherwise.
        """
        return self.record is not None and self.error is None


# endregion