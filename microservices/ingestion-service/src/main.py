"""MAIN (INGESTION-SERVICE APPLICATION)
    Description: Entry point and composition root of the Ingestion-Service microservice.
    Responsibility: Creates the FastAPI application, registers routes and exception handlers, and wires the database session factory, catalog seed coordinator, and ingestion service at startup.
    Independence: Dependencies can be injected, so tests do not need PostgreSQL or live PhysioNet access.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import asyncio
import os
from contextlib import asynccontextmanager

# Third party
from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

# Api layer
from api.exception_handlers import register_exception_handlers
from api.routes import internal_router, router as ingestion_router

# Business layer
from business.services import CatalogSeedService, IngestionService
from business.streaming.pubsub_broker import PubSubBroker

# Initialization
from initialization import create_session_factory

# Integration layer
from integration.models import DEFAULT_SOURCES
from integration.physionet_client import PhysioNetClient
from integration.physionet_streamer import PhysioNetStreamer

# endregion

# region Application


def create_app(
    session_factory: sessionmaker[Session] | None = None,
    seed_service: CatalogSeedService | None = None,
    physionet_client: PhysioNetClient | None = None,
    ingestion_service: IngestionService | None = None,
) -> FastAPI:
    """Create the application.

    Args:
        session_factory: Session factory to use; when None it is built at startup from DATABASE_URL.
        seed_service: Catalog seed coordinator to use; when None it is built at startup.
        physionet_client: Optional PhysioNet client injected into the seed service.
        ingestion_service: Background ingestion coordinator; when None it is built at startup.

    Returns:
        The configured application.
    """

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        state = application.state

        if not hasattr(state, "session_factory") or state.session_factory is None:
            state.session_factory = create_session_factory(os.environ["DATABASE_URL"])

        if not hasattr(state, "physionet_client") or state.physionet_client is None:
            state.physionet_client = physionet_client or PhysioNetClient(sources=DEFAULT_SOURCES)

        if not hasattr(state, "seed_service") or state.seed_service is None:
            state.seed_service = CatalogSeedService(
                session_factory=state.session_factory,
                client=state.physionet_client,
                sources=DEFAULT_SOURCES,
            )

        if not hasattr(state, "ingestion_service") or state.ingestion_service is None:
            streamer = PhysioNetStreamer()
            broker = PubSubBroker()
            state.ingestion_service = IngestionService(
                session_factory=state.session_factory,
                streamer=streamer,
                broker=broker,
            )

        try:
            yield
        finally:
            svc = getattr(state, "ingestion_service", None)
            if svc is not None:
                tasks = list(getattr(svc, "_tasks", {}).values())
                for task in tasks:
                    if not task.done():
                        task.cancel()
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)

    application = FastAPI(title="Ingestion Service", lifespan=lifespan)

    state = application.state
    state.session_factory = session_factory
    state.physionet_client = physionet_client
    state.seed_service = seed_service
    state.ingestion_service = ingestion_service

    register_exception_handlers(application)
    application.include_router(ingestion_router)
    application.include_router(internal_router)

    @application.get("/health")
    def health() -> dict[str, str]:
        """Report that the service is alive."""
        return {"status": "ok"}

    return application


app = create_app()

# endregion