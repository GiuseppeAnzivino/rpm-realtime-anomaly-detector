"""MAIN (INGESTION-SERVICE APPLICATION)
    Description: Entry point and composition root of the Ingestion-Service microservice.
    Responsibility: Creates the FastAPI application, registers routes and exception handlers, and builds the database and the dataset catalog from the environment at startup.
    Independence: Dependencies can be injected, so the tests do not need PostgreSQL or the real dataset.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import os
from collections.abc import Callable
from contextlib import asynccontextmanager

# Third party
from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

# Api layer
from api.exception_handlers import register_exception_handlers
from api.routes import router as ingestion_router

# Business layer
from business.services import DatasetCatalog, RecordService

# Initialization
from initialization import create_session_factory

# Integration layer
from integration import WfdbDatasetCatalog

# endregion

# region Application


def _build_seed_fn(catalog: DatasetCatalog) -> Callable[..., int] | None:
    """Build a progress-aware seed callback from the catalog when supported."""
    seed_method = getattr(catalog, "seed_from_physionet", None)
    if not callable(seed_method):
        return None

    def _seed(on_progress: Callable[..., None] | None = None) -> int:
        return seed_method(on_progress=on_progress)

    return _seed


def create_app(
    session_factory: sessionmaker[Session] | None = None,
    catalog: DatasetCatalog | None = None,
    record_service: RecordService | None = None,
) -> FastAPI:
    """Create the application.

    Args:
        session_factory: Session factory to use; when None it is built at startup from DATABASE_URL.
        catalog: Dataset catalog to use; when None it is built at startup from PhysioNet via WFDB.
        record_service: Record service to use; when None it is built from the catalog.

    Returns:
        The configured application.
    """

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if getattr(application.state, "session_factory", None) is None:
            application.state.session_factory = create_session_factory(os.environ["DATABASE_URL"])

        if getattr(application.state, "catalog", None) is None:
            application.state.catalog = WfdbDatasetCatalog(
                session_factory=application.state.session_factory
            )

        if getattr(application.state, "record_service", None) is None:
            active_catalog = application.state.catalog
            application.state.record_service = RecordService(
                catalog=active_catalog,
                seed_fn=_build_seed_fn(active_catalog),
            )

        yield

    application = FastAPI(title="Ingestion Service", lifespan=lifespan)
    if session_factory is not None:
        application.state.session_factory = session_factory
    if catalog is not None:
        application.state.catalog = catalog
        if record_service is None:
            application.state.record_service = RecordService(
                catalog=catalog,
                seed_fn=_build_seed_fn(catalog),
            )
    if record_service is not None:
        application.state.record_service = record_service

    register_exception_handlers(application)
    application.include_router(ingestion_router)

    @application.get("/health")
    def health() -> dict[str, str]:
        """Report that the service is alive."""
        return {"status": "ok"}

    return application


app = create_app()

# endregion