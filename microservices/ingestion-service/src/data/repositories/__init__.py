"""DATA LAYER (REPOSITORIES PACKAGE)
    Description: Single access point to the repositories of the data layer.
    Responsibility: Re-exports the repositories, so that the business layer imports them from one place.
    Independence: No dependency on the business or presentation layers.
"""

from data.repositories.catalog_repository import CatalogRepository
from data.repositories.patient_assignment_repository import PatientAssignmentRepository
from data.repositories.patient_repository import PatientRepository

__all__ = [
    "CatalogRepository",
    "PatientAssignmentRepository",
    "PatientRepository",
]