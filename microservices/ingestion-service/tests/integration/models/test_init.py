"""TEST SUITE (UNIT TESTS)
    Description: Tests of the integration.models package.
    Responsibility: Verifies __all__ exports and that re-exported symbols match their source submodules.
    Independence: Pure unit test; no database or network needed.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Integration models
import integration.models as package
from integration.models import header_fetch, physionet_sources, stream_payload

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the expected public integration model exports."""
    expected = [
        "DEFAULT_SOURCES",
        "DatasetSourceConfig",
        "FetchedSignalPayload",
        "HeaderFetchResult",
        "DiscoveredRecord",
        "is_excluded_record",
    ]
    assert len(package.__all__) == len(expected)
    assert set(package.__all__) == set(expected)


def test_exports_are_the_module_symbols():
    """Verify that re-exported symbols are the exact objects defined in their submodules."""
    assert package.HeaderFetchResult is header_fetch.HeaderFetchResult
    assert package.DEFAULT_SOURCES is physionet_sources.DEFAULT_SOURCES
    assert package.DatasetSourceConfig is physionet_sources.DatasetSourceConfig
    assert package.DiscoveredRecord is physionet_sources.DiscoveredRecord
    assert package.is_excluded_record is physionet_sources.is_excluded_record
    assert package.FetchedSignalPayload is stream_payload.FetchedSignalPayload


# endregion
