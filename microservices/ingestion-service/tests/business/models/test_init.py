"""TEST SUITE (UNIT TESTS)
    Description: Tests of the business.models package.
    Responsibility: Verifies the public names and that the re-exported classes are the ones defined in the modules.
    Independence: No database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Business layer
import business.models as package
from business.models import dataset

#endregion

#region Package Tests

def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported value objects."""
    assert sorted(package.__all__) == ["DatasetRecord", "SignalInfo"]


def test_exports_are_the_module_classes():
    """Verify that the re-exported classes are the ones defined in the modules."""
    assert package.DatasetRecord is dataset.DatasetRecord
    assert package.SignalInfo is dataset.SignalInfo

#endregion