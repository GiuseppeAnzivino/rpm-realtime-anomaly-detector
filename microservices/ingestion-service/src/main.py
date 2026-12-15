"""MAIN (INGESTION-SERVICE APPLICATION)
    Description: Entry point and composition root of the Ingestion-Service microservice.
    Responsibility: Creates the FastAPI application, registers routes and exception handlers, and builds the database and the dataset catalog from the environment at startup.
    Independence: Dependencies can be injected, so the tests do not need PostgreSQL or the real dataset.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import os
from contextlib import asynccontextmanager

# Third party
from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

# Api layer
from api.exception_handlers import register_exception_handlers
from api.routes import router as ingestion_router

# Business layer
from business.services import DatasetCatalog

# Data layer
from data.models import Base

# Initialization
from initialization import create_session_factory

# Integration layer
from integration import WfdbDatasetCatalog

#endregion

#region Application

def create_app(
    session_factory: sessionmaker[Session] | None = None,
    catalog: DatasetCatalog | None = None,
) -> FastAPI:
    """Create the application.

    Args:
        session_factory: Session factory to use; when None it is built at startup from DATABASE_URL.
        catalog: Dataset catalog to use; when None it is built at startup from DATASETS_DIR.

    Returns:
        The configured application.
    """

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if getattr(application.state, "session_factory", None) is None:
            application.state.session_factory = create_session_factory(os.environ["DATABASE_URL"])

        engine = application.state.session_factory.kw.get("bind")
        if engine is not None:
            Base.metadata.create_all(bind=engine)

        catalog_session: Session | None = None
        if getattr(application.state, "catalog", None) is None:
            catalog_session = application.state.session_factory()
            catalog_instance = WfdbDatasetCatalog(session=catalog_session)
            catalog_instance.seed_from_physionet()
            application.state.catalog = catalog_instance

        try:
            yield
        finally:
            if catalog_session is not None:
                catalog_session.close()

    application = FastAPI(title="Ingestion Service", lifespan=lifespan)
    if session_factory is not None:
        application.state.session_factory = session_factory
    if catalog is not None:
        application.state.catalog = catalog

    register_exception_handlers(application)
    application.include_router(ingestion_router)

    @application.get("/health")
    def health() -> dict[str, str]:
        """Report that the service is alive."""
        return {"status": "ok"}

    return application


app = create_app()

#endregion