"""TEST SUITE (UNIT TESTS)
    Description: Tests of the exception handlers.
    Responsibility: Verifies the HTTP status and message of every application exception raised by POST /patients.
    Independence: Application with in-memory database and fake catalog.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# No imports needed beyond the shared client fixture.

#endregion

#region Handler Tests

def test_unknown_record_answers_404(client):
    """Verify that a record outside the catalog answers 404."""
    response = client.post("/patients", json={"record": "999", "signals": ["MLII"], "label": "Mario"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Dataset record not found"}


def test_unreadable_record_answers_503(client):
    """Verify that an unreadable record answers 503."""
    response = client.post("/patients", json={"record": "broken", "signals": ["MLII"], "label": "Mario"})

    assert response.status_code == 503
    assert response.json() == {"detail": "Dataset record unavailable"}


def test_unknown_signal_answers_422(client):
    """Verify that a signal absent from the record answers 422 naming the signal."""
    response = client.post("/patients", json={"record": "100", "signals": ["ECG"], "label": "Mario"})

    assert response.status_code == 422
    assert "ECG" in response.json()["detail"]


def test_duplicate_label_answers_409(client):
    """Verify that a label already used, ignoring case and spaces, answers 409."""
    client.post("/patients", json={"record": "100", "signals": ["MLII"], "label": "Mario"})

    response = client.post("/patients", json={"record": "100", "signals": ["V5"], "label": " mario "})

    assert response.status_code == 409
    assert response.json() == {"detail": "A patient with this label already exists"}

#endregion