"""INTEGRATION LAYER (PACKAGE)
    Description: Integration of the Ingestion-Service with external resources.
    Responsibility: Re-exports the PhysioNet client, signal streamer, and integration models.
    Independence: Depends on integration submodules, business models, and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Integration layer
from integration.models import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    DiscoveredRecord,
    FetchedSignalPayload,
    HeaderFetchResult,
    is_excluded_record,
)
from integration.physionet_client import PhysioNetClient, DEFAULT_HEADER_WORKERS
from integration.physionet_streamer import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_RETRY_BASE_DELAY_S,
    PhysioNetStreamer,
)

# endregion

__all__ = [
    "DEFAULT_HEADER_WORKERS",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_RETRY_BASE_DELAY_S",
    "DEFAULT_SOURCES",
    "DatasetSourceConfig",
    "DiscoveredRecord",
    "FetchedSignalPayload",
    "HeaderFetchResult",
    "PhysioNetClient",
    "PhysioNetStreamer",
    "is_excluded_record",
]