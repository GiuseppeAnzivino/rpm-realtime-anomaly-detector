"""EXCEPTIONS (PACKAGE)
    Description: Single access point to the application errors.
    Responsibility: Re-exports every exception class, so that any layer imports them from one place.
    Independence: No dependency on the application layers.
"""

from exceptions.data_layer_errors import (
    DataLayerError,
    DuplicateAssignmentError,
    DuplicatePatientError,
    PatientNotFoundError,
)
from exceptions.dataset_errors import (
    DatasetError,
    DatasetRecordNotFoundError,
    DatasetUnreadableError,
    InvalidSignalSelectionError,
)
from exceptions.ingestion_errors import (
    IngestionError,
    PubSubDeliveryError,
    StreamMetadataError,
    StreamStateError,
    UpstreamFetchError,
    UpstreamRateLimitError,
)

__all__ = [
    "DataLayerError",
    "DuplicateAssignmentError",
    "DuplicatePatientError",
    "PatientNotFoundError",
    "DatasetError",
    "DatasetRecordNotFoundError",
    "DatasetUnreadableError",
    "InvalidSignalSelectionError",
    "IngestionError",
    "PubSubDeliveryError",
    "StreamMetadataError",
    "StreamStateError",
    "UpstreamFetchError",
    "UpstreamRateLimitError",
]