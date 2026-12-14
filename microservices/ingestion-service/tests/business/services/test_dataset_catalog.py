"""TEST SUITE (UNIT TESTS)
    Description: Tests of the dataset catalog interface.
    Responsibility: Verifies that the protocol accepts an object with the two catalog operations and rejects any other.
    Independence: No database needed, uses the fake catalog of the shared fixtures.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Business layer
from business.services.dataset_catalog import DatasetCatalog

#endregion

#region Protocol Tests

def test_fake_catalog_satisfies_the_protocol(catalog):
    """Verify that an object with list_records and get_record is a DatasetCatalog."""
    assert isinstance(catalog, DatasetCatalog)


def test_object_without_the_operations_is_not_a_catalog():
    """Verify that an unrelated object does not satisfy the protocol."""
    assert not isinstance(object(), DatasetCatalog)

#endregion