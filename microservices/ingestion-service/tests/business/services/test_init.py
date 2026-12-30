"""TEST SUITE (UNIT TESTS)
    Description: Tests of the business.services package.
    Responsibility: Verifies the public names and that the re-exported classes are the ones defined in the modules.
    Independence: No database needed.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Business layer
import business.services as package
from business.services import (
    assignment_service,
    catalog_seed_service,
    ingestion_service,
    patient_service,
    record_service,
)

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported names."""
    assert sorted(package.__all__) == [
        "AssignmentService",
        "CatalogSeedService",
        "IngestionService",
        "PatientService",
        "RecordService",
        "SeedProgress",
    ]


def test_exports_are_the_module_classes():
    """Verify that the re-exported classes are the ones defined in the modules."""
    assert package.AssignmentService is assignment_service.AssignmentService
    assert package.CatalogSeedService is catalog_seed_service.CatalogSeedService
    assert package.IngestionService is ingestion_service.IngestionService
    assert package.PatientService is patient_service.PatientService
    assert package.RecordService is record_service.RecordService
    assert package.SeedProgress is catalog_seed_service.SeedProgress


# endregion
