"""TEST SUITE (APPLICATION TESTS)
    Description: Tests of the Ingestion-Service entry point.
    Responsibility: Verifies that the application starts, builds dependencies without blocking network seeding, and answers the health check.
    Independence: Uses the FastAPI test client, without external network services.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
import pytest
from fastapi.testclient import TestClient

# Business layer
from business.services import RecordService

# Integration layer
from integration import WfdbDatasetCatalog

# Main
from main import app, create_app

# endregion

# region Health Endpoint Tests


def test_health_returns_ok():
    """Verify that the health endpoint answers 200 with the status payload."""
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# endregion

# region Application Tests


def test_routes_are_registered():
    """Verify that the patient and record routes are exposed."""
    paths = TestClient(create_app()).get("/openapi.json").json()["paths"]

    assert "/api/ingestion/patients" in paths
    assert "/api/ingestion/records" in paths


def test_startup_builds_dependencies_without_seeding(monkeypatch):
    """Verify that startup creates session_factory, WfdbDatasetCatalog, and RecordService without seeding."""
    seed_calls = 0
    seen_session_factories = []

    original_init = WfdbDatasetCatalog.__init__

    def spy_init(self, session=None, sources=None, *, session_factory=None):
        seen_session_factories.append(session_factory)
        if session_factory is not None:
            return original_init(
                self, session=session, sources=sources, session_factory=session_factory
            )
        return original_init(self, session=session, sources=sources)

    def fake_seed(self, on_progress=None) -> int:
        nonlocal seed_calls
        seed_calls += 1
        return 0

    monkeypatch.setattr(WfdbDatasetCatalog, "__init__", spy_init)
    monkeypatch.setattr(WfdbDatasetCatalog, "seed_from_physionet", fake_seed)
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    application = create_app()

    with TestClient(application):
        assert application.state.session_factory is not None
        assert isinstance(application.state.catalog, WfdbDatasetCatalog)
        assert isinstance(application.state.record_service, RecordService)
        assert len(seen_session_factories) == 1
        assert seen_session_factories[0] is application.state.session_factory
        assert seed_calls == 0


def test_startup_skips_seed_when_catalog_is_injected(monkeypatch):
    """Verify that startup does not seed when a catalog is already provided."""
    seed_calls = 0

    def fake_seed(self, on_progress=None) -> int:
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
        assert isinstance(application.state.record_service, RecordService)
        assert seed_calls == 0


def test_startup_preserves_injected_record_service(monkeypatch):
    """Verify that an explicit RecordService passed to create_app is kept."""
    monkeypatch.setenv("DATABASE_URL", "sqlite://")

    class DummyCatalog:
        def list_records(self):
            return ()

        def get_record(self, record: str):
            raise KeyError(record)

    custom_service = RecordService(catalog=DummyCatalog())
    application = create_app(catalog=DummyCatalog(), record_service=custom_service)

    with TestClient(application):
        assert application.state.record_service is custom_service


def test_startup_fails_without_database_url(monkeypatch):
    """Verify that startup fails when DATABASE_URL is not set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(KeyError):
        with TestClient(create_app()):
            pass


# endregion