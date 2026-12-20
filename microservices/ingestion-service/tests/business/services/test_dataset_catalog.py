"""TEST SUITE (UNIT TESTS)
    Description: Tests of the dataset catalog interface.
    Responsibility: Verifies that the protocol accepts an object with the two catalog operations and rejects any other.
    Independence: No database needed, uses the fake catalog of the shared fixtures.
"""

from __future__ import annotations  # Defer type annotation evaluation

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


def test_partial_catalog_implementations_do_not_satisfy_the_protocol():
    """Verify that objects implementing only one catalog method are rejected."""

    class OnlyListCatalog:
        """Fake object exposing only list_records."""

        def list_records(self):
            return ()

    class OnlyGetCatalog:
        """Fake object exposing only get_record."""

        def get_record(self, record: str):
            return record

    assert not isinstance(OnlyListCatalog(), DatasetCatalog)
    assert not isinstance(OnlyGetCatalog(), DatasetCatalog)

#endregion