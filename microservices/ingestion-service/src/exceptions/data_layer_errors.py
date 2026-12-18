"""EXCEPTIONS (DATA LAYER ERRORS)
    Description: Errors raised by the persistence of the Ingestion-Service.
    Responsibility: Gives a business meaning to the failures of the repositories, so that upper layers never depend on database errors.
    Independence: No dependency on persistence or web frameworks.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Data Layer Errors

class DataLayerError(Exception):
    """Base class for the errors raised by the data layer."""


class DuplicatePatientError(DataLayerError):
    """Raised when a patient with the same label already exists.

    Labels are compared without surrounding spaces and ignoring case.
    """

class PatientNotFoundError(DataLayerError):
    """Raised when a requested patient does not exist."""

class DuplicateAssignmentError(DataLayerError):
    """Raised when a patient is already assigned to the specified clinician."""

#endregion