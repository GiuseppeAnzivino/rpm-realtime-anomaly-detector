"""TEST SUITE (UNIT TESTS)
    Description: Tests of the integration package.
    Responsibility: Verifies __all__ exports and that re-exported symbols match their source modules.
    Independence: Pure unit test; no database or network needed.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Integration layer
import integration as package
from integration import models, physionet_client, physionet_streamer

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the expected public integration exports."""
    expected = [
        "DEFAULT_HEADER_WORKERS",
        "DEFAULT_MAX_RETRIES",
        "DEFAULT_RETRY_BASE_DELAY_S",
        "DEFAULT_SOURCES",
        "DatasetSourceConfig",
        "DiscoveredRecord",
        "FetchedSignalPayload",
        "HeaderFetchResult",
        "PhysioNetClient",
        "PhysioNetStreamer",
        "is_excluded_record",
    ]
    assert len(package.__all__) == len(expected)
    assert set(package.__all__) == set(expected)


def test_exports_are_the_module_symbols():
    """Verify that re-exported symbols are the exact objects defined in their submodules."""
    assert package.PhysioNetClient is physionet_client.PhysioNetClient
    assert package.DEFAULT_HEADER_WORKERS is physionet_client.DEFAULT_HEADER_WORKERS
    assert package.PhysioNetStreamer is physionet_streamer.PhysioNetStreamer
    assert package.DEFAULT_MAX_RETRIES is physionet_streamer.DEFAULT_MAX_RETRIES
    assert package.DEFAULT_RETRY_BASE_DELAY_S is physionet_streamer.DEFAULT_RETRY_BASE_DELAY_S
    assert package.DEFAULT_SOURCES is models.DEFAULT_SOURCES
    assert package.DatasetSourceConfig is models.DatasetSourceConfig
    assert package.DiscoveredRecord is models.DiscoveredRecord
    assert package.FetchedSignalPayload is models.FetchedSignalPayload
    assert package.HeaderFetchResult is models.HeaderFetchResult
    assert package.is_excluded_record is models.is_excluded_record


# endregion
