"""TEST SUITE (UNIT TESTS)
    Description: Tests of the api.routes package.
    Responsibility: Verifies the public names, re-exported routers, and prefix aggregation.
    Independence: No database needed.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
from fastapi import APIRouter

# Api layer
import api.routes as package
from api.routes import assignment, ingestion, internal, patients, records

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported routers."""
    assert sorted(package.__all__) == [
        "assignments_router",
        "ingestion_router",
        "internal_router",
        "patients_router",
        "records_router",
        "router",
    ]


def test_exports_are_the_module_routers():
    """Verify that the re-exported routers are the ones defined in the modules."""
    assert isinstance(package.router, APIRouter)
    assert package.router.prefix == "/api/ingestion"
    assert package.assignments_router is assignment.router
    assert package.ingestion_router is ingestion.router
    assert package.internal_router is internal.router
    assert package.patients_router is patients.router
    assert package.records_router is records.router

    included_prefixes = {getattr(route, "path", "") for route in package.router.routes}
    assert all("/internal" not in path for path in included_prefixes)


# endregion
