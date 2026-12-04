"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the initialization package.
    Responsibility: Verifies that the package re-exports exactly the initialization functions, as the very same objects defined in their modules.
    Independence: Import-only tests, no fixtures or database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Initialization layer
import initialization as package
from initialization.admin_bootstrap import bootstrap_admin
from initialization.init_db import init_db

#endregion

#region Public Interface

EXPECTED_EXPORTS = {
    "bootstrap_admin": bootstrap_admin,
    "init_db": init_db,
}


def test_all_lists_exactly_the_public_interface():
    """Verify that __all__ names every re-exported object and nothing else."""
    assert sorted(package.__all__) == sorted(EXPECTED_EXPORTS)


@pytest.mark.parametrize("name", EXPECTED_EXPORTS)
def test_package_reexports_the_same_object(name):
    """Verify that each name imported from the package is the object defined in its module."""
    assert getattr(package, name) is EXPECTED_EXPORTS[name]

#endregion