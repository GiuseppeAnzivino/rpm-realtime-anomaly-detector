"""EXCEPTIONS (INGESTION ERRORS)
    Description: Errors raised during PhysioNet acquisition, stream lifecycle, and pub/sub delivery.
    Responsibility: Distinguishes upstream failures, rate limiting, invalid stream state, and missing metadata.
    Independence: No dependency on persistence, brokers, or web frameworks.
"""

from __future__ import annotations

#region Ingestion Errors

class IngestionError(Exception):
    """Base class for errors raised by the ingestion and replay engine."""


class UpstreamFetchError(IngestionError):
    """Raised when PhysioNet cannot be reached or returns a transient fetch failure."""


class UpstreamRateLimitError(UpstreamFetchError):
    """Raised when PhysioNet throttles requests (e.g., HTTP 429)."""


class StreamMetadataError(IngestionError):
    """Raised when patient/assignment metadata required to start a stream is missing or invalid."""


class StreamStateError(IngestionError):
    """Raised on invalid stream lifecycle transitions (e.g., already running or already stopped)."""


class PubSubDeliveryError(IngestionError):
    """Raised when publishing or subscribing on the internal stream broker fails."""

#endregion