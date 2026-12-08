"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the repositories package of the data access layer.
    Responsibility: Verifies that the package re-exports exactly the repository classes, as the very same objects defined in their modules.
    Independence: Import-only tests, no fixtures or database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Data access layer
import data.repositories as package
from data.repositories.refresh_token_repository import RefreshTokenRepository
from data.repositories.user_repository import UserRepository

#endregion

#region Public Interface

EXPECTED_EXPORTS = {
    "RefreshTokenRepository": RefreshTokenRepository,
    "UserRepository": UserRepository,
}


def test_all_lists_exactly_the_public_interface():
    """Verify that __all__ names every re-exported object and nothing else."""
    assert sorted(package.__all__) == sorted(EXPECTED_EXPORTS)


@pytest.mark.parametrize("name", EXPECTED_EXPORTS)
def test_package_reexports_the_same_object(name):
    """Verify that each name imported from the package is the object defined in its module."""
    assert getattr(package, name) is EXPECTED_EXPORTS[name]

#endregion