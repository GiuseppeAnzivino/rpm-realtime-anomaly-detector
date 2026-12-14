"""TEST SUITE (UNIT TESTS)
    Description: Tests of the exceptions package.
    Responsibility: Verifies the public names and that the re-exported classes are the ones defined in the modules.
    Independence: No dependencies.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Application exceptions
import exceptions as package
from exceptions import authentication_errors

#endregion

#region Package Tests

def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported errors."""
    assert sorted(package.__all__) == ["AuthenticationError", "InvalidTokenError"]


def test_exports_are_the_module_classes():
    """Verify that the re-exported classes are the ones defined in the modules."""
    assert package.AuthenticationError is authentication_errors.AuthenticationError
    assert package.InvalidTokenError is authentication_errors.InvalidTokenError

#endregion