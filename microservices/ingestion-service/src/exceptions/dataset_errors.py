"""EXCEPTIONS (DATASET ERRORS)
    Description: Errors raised when the requested data cannot be provided by the dataset.
    Responsibility: Distinguishes a record that does not exist, a record that cannot be read and a signal selection the record cannot satisfy.
    Independence: No dependency on persistence or web frameworks.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Dataset Errors

class DatasetError(Exception):
    """Base class for the errors raised by the dataset catalog."""


class DatasetRecordNotFoundError(DatasetError):
    """Raised when the requested record is not in the dataset."""


class DatasetUnreadableError(DatasetError):
    """Raised when the files of a record cannot be read (storage problem, not a request problem)."""


class InvalidSignalSelectionError(DatasetError):
    """Raised when a requested signal is not available in the record."""

#endregion