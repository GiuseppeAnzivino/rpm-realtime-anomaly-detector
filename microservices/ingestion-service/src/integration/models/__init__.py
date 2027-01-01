"""INTEGRATION LAYER (MODELS PACKAGE)
    Description: Package exports for PhysioNet integration models and helpers.
    Responsibility: Re-exports source configurations, discovery models, fetch results, stream payloads, and exclusion helpers.
    Independence: Depends only on integration model submodules without ORM or transport coupling.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Integration models
from integration.models.header_fetch import HeaderFetchResult
from integration.models.physionet_sources import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    DiscoveredRecord,
    is_excluded_record,
)
from integration.models.stream_payload import FetchedSignalPayload

# endregion

__all__ = [
    "DEFAULT_SOURCES",
    "DatasetSourceConfig",
    "DiscoveredRecord",
    "FetchedSignalPayload",
    "HeaderFetchResult",
    "is_excluded_record",
]