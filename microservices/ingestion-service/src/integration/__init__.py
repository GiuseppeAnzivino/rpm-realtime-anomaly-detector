"""INTEGRATION LAYER (PACKAGE)
    Description: Integration of the Ingestion-Service with external resources.
    Responsibility: Re-exports the PhysioNet client and integration models.
    Independence: Depends on integration submodules, business models, and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Integration layer
from integration.models import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    DiscoveredRecord,
    HeaderFetchResult,
    is_excluded_record,
)
from integration.physionet_client import PhysioNetClient, DEFAULT_HEADER_WORKERS

# endregion

__all__ = [
    "DEFAULT_HEADER_WORKERS",
    "DEFAULT_SOURCES",
    "DatasetSourceConfig",
    "DiscoveredRecord",
    "HeaderFetchResult",
    "PhysioNetClient",
    "is_excluded_record",
]