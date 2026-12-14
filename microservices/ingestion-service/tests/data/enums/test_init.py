"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the data enums package.
    Responsibility: Verifies that the package exports exactly the enumerations and that each one is the very class defined in its module.
    Independence: Plain enums, no fixtures needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Data layer
import data.enums as enums
from data.enums import ingestion_state

#endregion

#region Package Export Tests

def test_package_exports_exactly_the_enumerations():
    """Verify that the public interface lists every enumeration and nothing else."""
    assert set(enums.__all__) == {"IngestionState"}


def test_ingestion_state_is_reexported():
    """Verify that the package exposes the very class defined in its module."""
    assert enums.IngestionState is ingestion_state.IngestionState

#endregion