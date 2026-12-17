"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the data repositories package.
    Responsibility: Verifies that the package exports exactly the repositories and that each one is the very class defined in its module.
    Independence: No database needed, only the classes are compared.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Data layer
import data.repositories as repositories
from data.repositories import (
    catalog_repository,
    patient_assignment_repository,
    patient_repository,
)

#endregion

#region Package Export Tests

def test_package_exports_exactly_the_repositories():
    """Verify that the public interface lists every repository and nothing else."""
    assert set(repositories.__all__) == {
        "CatalogRepository",
        "PatientAssignmentRepository",
        "PatientRepository",
    }


def test_patient_repository_is_reexported():
    """Verify that the package exposes the very class defined in its module."""
    assert repositories.PatientRepository is patient_repository.PatientRepository


def test_patient_assignment_repository_is_reexported():
    """Verify that the package exposes the very class defined in its module."""
    assert (
        repositories.PatientAssignmentRepository
        is patient_assignment_repository.PatientAssignmentRepository
    )


def test_catalog_repository_is_reexported():
    """Verify that the package exposes the catalog repository class from its module."""
    assert repositories.CatalogRepository is catalog_repository.CatalogRepository

#endregion