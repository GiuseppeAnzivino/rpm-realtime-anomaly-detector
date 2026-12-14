"""EXCEPTIONS (PACKAGE)
    Description: Single access point to the application errors.
    Responsibility: Re-exports every exception class, so that any layer imports them from one place.
    Independence: No dependency on the application layers.
"""

from exceptions.data_layer_errors import DataLayerError, DuplicatePatientError
from exceptions.dataset_errors import (
    DatasetError,
    DatasetRecordNotFoundError,
    DatasetUnreadableError,
    InvalidSignalSelectionError,
)

__all__ = [
    "DataLayerError",
    "DuplicatePatientError",
    "DatasetError",
    "DatasetRecordNotFoundError",
    "DatasetUnreadableError",
    "InvalidSignalSelectionError",
]