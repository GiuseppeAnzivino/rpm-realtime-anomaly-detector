"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the models package of the data access layer.
    Responsibility: Verifies that the package re-exports the declarative base and all ORM models, as the very same objects defined in their modules.
    Independence: Import-only tests, no fixtures or database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Data access layer
import data.models as package
from data.models.app_setting import AppSetting
from data.models.base import Base
from data.models.refresh_token import RefreshToken
from data.models.user import User

#endregion

#region Public Interface

EXPECTED_EXPORTS = {
    "Base": Base,
    "AppSetting": AppSetting,
    "RefreshToken": RefreshToken,
    "User": User,
}


def test_all_lists_exactly_the_public_interface():
    """Verify that __all__ names every re-exported object and nothing else."""
    assert sorted(package.__all__) == sorted(EXPECTED_EXPORTS)


@pytest.mark.parametrize("name", EXPECTED_EXPORTS)
def test_package_reexports_the_same_object(name):
    """Verify that each name imported from the package is the object defined in its module."""
    assert getattr(package, name) is EXPECTED_EXPORTS[name]

#endregion