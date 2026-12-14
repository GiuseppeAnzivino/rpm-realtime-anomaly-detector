"""TEST SUITE (APPLICATION TESTS)
    Description: Tests of the Ingestion-Service entry point.
    Responsibility: Verifies that the application starts and answers the health check.
    Independence: Uses the FastAPI test client, without database or external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party
from fastapi.testclient import TestClient

# Application
from main import app

#endregion

#region Health Endpoint Tests

def test_health_returns_ok():
    """Verify that the health endpoint answers 200 with the status payload."""
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

#endregion