"""TEST SUITE (UNIT TESTS)
    Description: Tests of the business.models package.
    Responsibility: Verifies the public names and that the re-exported class is the one defined in the module.
    Independence: No dependencies.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Business layer
import business.models as package
from business.models import caller

#endregion

#region Package Tests

def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported model."""
    assert package.__all__ == ["Caller"]


def test_exports_are_the_module_classes():
    """Verify that the re-exported class is the one defined in the module."""
    assert package.Caller is caller.Caller

#endregion