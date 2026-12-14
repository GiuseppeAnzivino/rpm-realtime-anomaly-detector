"""TEST SUITE (UNIT TESTS)
    Description: Tests of the IngestionState enumeration.
    Responsibility: Verifies the stable set of values, the rejection of unknown values and the string behaviour.
    Independence: Plain enum, no fixtures needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest

# Data layer
from data.enums import IngestionState

#endregion

#region Ingestion State Tests

def test_ingestion_state_values_are_stable():
    """Verify that the states are exactly the ones stored in the database."""
    assert {state.value for state in IngestionState} == {
        "IDLE",
        "RUNNING",
        "PAUSED",
        "STOPPED",
        "COMPLETED",
        "FAILED",
    }


def test_ingestion_state_rejects_unknown_value():
    """Verify that a state that does not exist cannot be built."""
    with pytest.raises(ValueError):
        IngestionState("SLEEPING")


def test_ingestion_state_behaves_as_string():
    """Verify that a state is equal to its string, for serialization and comparisons."""
    assert IngestionState.IDLE == "IDLE"
    assert IngestionState.FAILED == "FAILED"


def test_ingestion_state_is_built_from_value():
    """Verify that a state read from the database is rebuilt as the enum member."""
    assert IngestionState("RUNNING") is IngestionState.RUNNING

#endregion