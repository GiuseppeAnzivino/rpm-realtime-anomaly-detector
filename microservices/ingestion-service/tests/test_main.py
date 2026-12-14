"""TEST SUITE (APPLICATION TESTS)
    Description: Tests of the Ingestion-Service entry point.
    Responsibility: Verifies that the application starts and answers the health check.
    Independence: Uses the FastAPI test client, without database or external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest
from fastapi.testclient import TestClient

# Integration layer
from integration import WfdbDatasetCatalog

# Main
from main import app, create_app

#endregion

#region Health Endpoint Tests

def test_health_returns_ok():
    """Verify that the health endpoint answers 200 with the status payload."""
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

#endregion

#region Application Tests

def test_routes_are_registered():
    """Verify that the patient and record routes are exposed."""
    paths = TestClient(create_app()).get("/openapi.json").json()["paths"]

    assert "/patients" in paths
    assert "/records" in paths


def test_startup_builds_the_dependencies_from_the_environment(monkeypatch, tmp_path):
    """Verify that startup creates the session factory and the catalog from the environment."""
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    application = create_app()

    with TestClient(application):
        assert application.state.session_factory is not None
        assert isinstance(application.state.catalog, WfdbDatasetCatalog)


def test_startup_fails_without_database_url(monkeypatch):
    """Verify that startup fails when DATABASE_URL is not set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(KeyError):
        with TestClient(create_app()):
            pass

#endregion