"""INTEGRATION LAYER PACKAGE
    Description: External and inter-service HTTP/stream clients for Gateway-Service.
    Responsibility: Exposes integration clients used by business services and composition roots.
    Independence: Keeps transport details isolated from FastAPI routes and domain models.
"""

from __future__ import annotations

# region Import

from integration.ingestion_stream_client import (
    IngestionStreamClient,
    IngestionStreamError,
)

# endregion

__all__ = [
    "IngestionStreamClient",
    "IngestionStreamError",
]