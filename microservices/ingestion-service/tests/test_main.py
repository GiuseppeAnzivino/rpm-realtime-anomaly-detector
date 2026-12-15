"""TEST SUITE (APPLICATION TESTS)
    Description: Tests of the Ingestion-Service entry point.
    Responsibility: Verifies that the application starts, initializes the schema, seeds the catalog when needed, and answers the health check.
    Independence: Uses the FastAPI test client, without database or external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest
from fastapi.testclient import TestClient

# Data layer
from data.models import Base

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

    assert "/api/ingestion/patients" in paths
    assert "/api/ingestion/records" in paths


def test_startup_builds_dependencies_creates_tables_and_seeds(monkeypatch):
    """Verify that startup creates the session factory, initializes schema, and seeds the catalog."""
    seed_calls = 0
    created_binds = []
    original_create_all = Base.metadata.create_all

    def fake_create_all(bind=None, *args, **kwargs):
        created_binds.append(bind)
        return original_create_all(bind=bind, *args, **kwargs)

    def fake_seed(self) -> int:
        nonlocal seed_calls
        seed_calls += 1
        return 0

    monkeypatch.setattr(Base.metadata, "create_all", fake_create_all)
    monkeypatch.setattr(WfdbDatasetCatalog, "seed_from_physionet", fake_seed)
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    application = create_app()

    with TestClient(application):
        assert application.state.session_factory is not None
        assert isinstance(application.state.catalog, WfdbDatasetCatalog)
        assert len(created_binds) >= 1
        assert created_binds[-1] is application.state.session_factory.kw.get("bind")
        assert seed_calls == 1


def test_startup_skips_seed_when_catalog_is_injected(monkeypatch):
    """Verify that startup does not re-seed when a catalog is already provided."""
    seed_calls = 0

    def fake_seed(self) -> int:
        nonlocal seed_calls
        seed_calls += 1
        return 0

    monkeypatch.setattr(WfdbDatasetCatalog, "seed_from_physionet", fake_seed)
    monkeypatch.setenv("DATABASE_URL", "sqlite://")

    class DummyCatalog:
        def list_records(self):
            return ()

        def get_record(self, record: str):
            raise KeyError(record)

    application = create_app(catalog=DummyCatalog())

    with TestClient(application):
        assert seed_calls == 0


def test_startup_fails_without_database_url(monkeypatch):
    """Verify that startup fails when DATABASE_URL is not set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(KeyError):
        with TestClient(create_app()):
            pass

#endregion