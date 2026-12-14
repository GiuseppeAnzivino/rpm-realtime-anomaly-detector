"""TEST SUITE (UNIT TESTS)
    Description: Tests of the integration package.
    Responsibility: Verifies the public names and that the re-exported class is the one defined in the module.
    Independence: No database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Integration layer
import integration as package
from integration import wfdb_dataset_catalog

#endregion

#region Package Tests

def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported class."""
    assert package.__all__ == ["WfdbDatasetCatalog"]


def test_exports_are_the_module_classes():
    """Verify that the re-exported class is the one defined in the module."""
    assert package.WfdbDatasetCatalog is wfdb_dataset_catalog.WfdbDatasetCatalog

#endregion