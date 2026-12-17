"""TEST SUITE (UNIT TESTS)
    Description: Tests of the api.routes package.
    Responsibility: Verifies the public names and that the re-exported routers are the ones defined in the modules.
    Independence: No database needed.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Api layer
import api.routes as package
from api.routes import assignment, patients, records

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported routers."""
    assert sorted(package.__all__) == [
        "assignments_router",
        "patients_router",
        "records_router",
        "router",
    ]


def test_exports_are_the_module_routers():
    """Verify that the re-exported routers are the ones defined in the modules."""
    assert package.assignments_router is assignment.router
    assert package.patients_router is patients.router
    assert package.records_router is records.router


# endregion