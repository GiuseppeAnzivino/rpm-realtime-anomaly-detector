"""TEST SUITE (APPLICATION TESTS)
    Description: Tests of the Ingestion-Service entry point.
    Responsibility: Verifies that the application starts, wires session_factory, PhysioNetClient,
    CatalogSeedService, and IngestionService without blocking network seeding, exposes public and
    internal routes, preserves injected overrides, cancels active background tasks on shutdown,
    fails without DATABASE_URL, and answers health/OpenAPI checks.
    Independence: Uses the FastAPI test client and monkeypatch, without external network services.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import asyncio
from types import SimpleNamespace
import uuid

# Third party
from fastapi.testclient import TestClient
import pytest

# Business layer
from business.services import CatalogSeedService, IngestionService

# Integration layer
from integration.models import DEFAULT_SOURCES
from integration.physionet_client import PhysioNetClient

# Main
import main as main_module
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
    """Verify that public patient, record, ingestion, and internal stream routes are exposed."""
    paths = TestClient(create_app()).get("/openapi.json").json()["paths"]

    assert "/api/ingestion/patients" in paths
    assert "/api/ingestion/records" in paths
    assert "/api/ingestion/ingestions/{patient_id}/start" in paths
    assert "/api/ingestion/ingestions/{patient_id}/stop" in paths
    assert "/api/ingestion/ingestions/{patient_id}/status" in paths
    assert "/internal/streams/{patient_id}" in paths


def test_startup_builds_dependencies_without_seeding(monkeypatch):
    """Verify that startup creates session_factory, PhysioNetClient, CatalogSeedService, and IngestionService."""
    seed_calls = 0
    seen_factories = []
    seen_clients = []
    seen_sources = []

    def fixture_create_session_factory(database_url: str):
        assert database_url == "sqlite://"

        def factory():
            return SimpleNamespace()

        return factory

    def fixture_seed_catalog(self, *args, **kwargs):
        nonlocal seed_calls
        seed_calls += 1
        return 0, SimpleNamespace()

    def fixture_start_seed(self, *args, **kwargs):
        nonlocal seed_calls
        seed_calls += 1
        return SimpleNamespace()

    original_seed_init = CatalogSeedService.__init__

    def fixture_spy_seed_init(
        self,
        session_factory,
        client=None,
        sources=DEFAULT_SOURCES,
        *,
        batch_size=25,
    ):
        seen_factories.append(session_factory)
        seen_clients.append(client)
        seen_sources.append(sources)
        return original_seed_init(
            self,
            session_factory,
            client=client,
            sources=sources,
            batch_size=batch_size,
        )

    monkeypatch.setattr(main_module, "create_session_factory", fixture_create_session_factory)
    monkeypatch.setattr(CatalogSeedService, "__init__", fixture_spy_seed_init)
    monkeypatch.setattr(CatalogSeedService, "seed_catalog", fixture_seed_catalog)
    monkeypatch.setattr(CatalogSeedService, "start_seed", fixture_start_seed)
    monkeypatch.setenv("DATABASE_URL", "sqlite://")

    application = create_app()

    with TestClient(application):
        assert callable(application.state.session_factory)
        assert isinstance(application.state.physionet_client, PhysioNetClient)
        assert isinstance(application.state.seed_service, CatalogSeedService)
        assert isinstance(application.state.ingestion_service, IngestionService)
        assert seen_factories == [application.state.session_factory]
        assert seen_clients == [application.state.physionet_client]
        assert seen_sources == [DEFAULT_SOURCES]
        assert seed_calls == 0


def test_startup_preserves_injected_overrides(monkeypatch):
    """Verify that explicit session_factory, physionet_client, seed_service, and ingestion_service are kept."""
    seed_calls = 0

    def fixture_seed_catalog(self, *args, **kwargs):
        nonlocal seed_calls
        seed_calls += 1
        return 0, SimpleNamespace()

    monkeypatch.setattr(CatalogSeedService, "seed_catalog", fixture_seed_catalog)

    def custom_factory():
        return SimpleNamespace()

    custom_client = PhysioNetClient(sources=DEFAULT_SOURCES)
    custom_seed_service = CatalogSeedService(
        session_factory=custom_factory,
        client=custom_client,
        sources=DEFAULT_SOURCES,
    )
    custom_ingestion_service = SimpleNamespace(_tasks={})

    application = create_app(
        session_factory=custom_factory,
        seed_service=custom_seed_service,
        physionet_client=custom_client,
        ingestion_service=custom_ingestion_service,
    )

    with TestClient(application):
        assert application.state.session_factory is custom_factory
        assert application.state.physionet_client is custom_client
        assert application.state.seed_service is custom_seed_service
        assert application.state.ingestion_service is custom_ingestion_service
        assert seed_calls == 0


def test_shutdown_cancels_active_ingestion_tasks():
    """Verify that lifespan shutdown cancels any in-flight background ingestion tasks."""
    holder = SimpleNamespace(_tasks={})
    application = create_app(
        session_factory=lambda: SimpleNamespace(),
        seed_service=SimpleNamespace(),
        physionet_client=SimpleNamespace(),
        ingestion_service=holder,
    )

    captured_task: dict[str, asyncio.Task] = {}

    async def fixture_run_lifespan_check():
        async with application.router.lifespan_context(application):
            async def fixture_worker():
                await asyncio.sleep(60)

            task = asyncio.create_task(fixture_worker())
            holder._tasks[uuid.uuid4()] = task
            captured_task["task"] = task

        assert captured_task["task"].cancelled() is True
        assert captured_task["task"].done() is True

    asyncio.run(fixture_run_lifespan_check())


def test_startup_fails_without_database_url(monkeypatch):
    """Verify that startup fails when DATABASE_URL is not set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(KeyError):
        with TestClient(create_app()):
            pass


# endregion
