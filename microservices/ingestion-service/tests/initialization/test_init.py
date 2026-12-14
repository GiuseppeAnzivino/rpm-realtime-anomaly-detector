"""TEST SUITE (UNIT TESTS)
    Description: Tests of the initialization package.
    Responsibility: Verifies the public names and that the re-exported function is the one defined in the module.
    Independence: No database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Initialization
import initialization as package
from initialization import database

#endregion

#region Package Tests

def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported function."""
    assert package.__all__ == ["create_session_factory"]


def test_exports_are_the_module_functions():
    """Verify that the re-exported function is the one defined in the module."""
    assert package.create_session_factory is database.create_session_factory

#endregion