"""TEST SUITE (UNIT TESTS)
    Description: Tests of the integration package.
    Responsibility: Verifies public exports in `__all__` and re-exported client symbols.
    Independence: No network, database, or FastAPI runtime required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Integration layer
import integration as package
from integration import IngestionStreamClient, IngestionStreamError
from integration.ingestion_stream_client import (
    IngestionStreamClient as ModuleIngestionStreamClient,
    IngestionStreamError as ModuleIngestionStreamError,
)

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that `__all__` lists the expected integration symbols."""
    assert sorted(package.__all__) == [
        "IngestionStreamClient",
        "IngestionStreamError",
    ]


def test_exports_match_module_definitions():
    """Verify that re-exported symbols match the definitions in `integration.ingestion_stream_client`."""
    assert IngestionStreamClient is ModuleIngestionStreamClient
    assert IngestionStreamError is ModuleIngestionStreamError
    assert issubclass(IngestionStreamError, RuntimeError)


# endregion
