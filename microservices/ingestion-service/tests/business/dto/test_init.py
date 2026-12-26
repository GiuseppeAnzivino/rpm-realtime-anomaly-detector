"""TEST SUITE (UNIT TESTS)
    Description: Tests of the business.dto package.
    Responsibility: Verifies __all__ exports and that re-exported symbols match their source module.
    Independence: Pure unit test; no database or external fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Business layer
import business.dto as package
from business.dto import catalog_dto

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the expected public business DTO exports."""
    assert set(package.__all__) == {
        "CatalogUpsertRow",
        "to_catalog_upsert_row",
        "to_domain_record",
    }


def test_exports_are_the_module_symbols():
    """Verify that re-exported symbols are the exact objects defined in catalog_dto."""
    assert package.CatalogUpsertRow is catalog_dto.CatalogUpsertRow
    assert package.to_catalog_upsert_row is catalog_dto.to_catalog_upsert_row
    assert package.to_domain_record is catalog_dto.to_domain_record


# endregion