"""TEST SUITE (UNIT TESTS)
    Description: Tests of the record routes.
    Responsibility: Verifies that GET /records lists the catalog records with the data of the dropdown.
    Independence: Application with in-memory database and fake catalog.
"""

from __future__ import annotations # Defer type annotation evaluation

#region List Tests

def test_list_records(client):
    """Verify that the records of the catalog are returned with signals and duration."""
    response = client.get("/api/ingestion/records")

    assert response.status_code == 200
    body = response.json()
    assert [item["record"] for item in body] == ["100"]
    assert body[0]["signals"] == [{"code": "MLII", "unit": "mV"}, {"code": "V5", "unit": "mV"}]
    assert body[0]["duration_seconds"] == 1805.6


def test_list_records_without_readable_records(empty_client):
    """Verify that a catalog with no readable record gives an empty list."""
    assert empty_client.get("/api/ingestion/records").json() == []

#endregion