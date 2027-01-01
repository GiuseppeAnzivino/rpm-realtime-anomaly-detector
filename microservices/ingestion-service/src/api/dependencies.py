"""API LAYER (DEPENDENCIES)
    Description: FastAPI dependencies of the Ingestion-Service routes.
    Responsibility: Provides a database session per request, service coordinators, and domain services.
    Independence: Reads the session factory and application-scoped services from app state.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections.abc import Iterator

# Third party
from fastapi import Depends, Request
from sqlalchemy.orm import Session

# Business layer
from business.services import (
    AssignmentService,
    CatalogSeedService,
    IngestionService,
    PatientService,
    RecordService,
)

# Data layer
from data.repositories import (
    CatalogRepository,
    PatientAssignmentRepository,
    PatientRepository,
)

# endregion

# region Dependencies


def get_session(request: Request) -> Iterator[Session]:
    """Provide a database session bound to the request lifecycle.

    Rolls back on failure before closing the session; commits are handled by
    the write use cases in the service layer.

    Args:
        request: Current request.

    Yields:
        A session created by the application session factory.
    """
    with request.app.state.session_factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise


def get_seed_service(request: Request) -> CatalogSeedService | None:
    """Provide the application-scoped catalog seed service if configured.

    Args:
        request: Current request.

    Returns:
        The CatalogSeedService stored in application state, or None if absent.
    """
    state = request.app.state
    if not hasattr(state, "seed_service"):
        return None
    return state.seed_service


def get_ingestion_service(request: Request) -> IngestionService:
    """Provide the application-scoped ingestion service.

    Args:
        request: Current request.

    Returns:
        The IngestionService stored in application state.

    Raises:
        RuntimeError: If the composition root has not configured ingestion_service.
    """
    state = request.app.state
    service = getattr(state, "ingestion_service", None)
    if service is None:
        raise RuntimeError("IngestionService is not configured on application state.")
    return service


def get_record_service(
    session: Session = Depends(get_session),
    seed_service: CatalogSeedService | None = Depends(get_seed_service),
) -> RecordService:
    """Provide a record service bound to the request session.

    Args:
        session: Session of the request.
        seed_service: Application-scoped catalog seed coordinator.

    Returns:
        The record service.
    """
    return RecordService(
        repository=CatalogRepository(session),
        seed_service=seed_service,
    )


def get_patient_service(
    session: Session = Depends(get_session),
) -> PatientService:
    """Provide a patient service bound to the request session.

    Args:
        session: Session of the request.

    Returns:
        The patient service.
    """
    return PatientService(
        repository=PatientRepository(session),
        catalog_repository=CatalogRepository(session),
        session=session,
    )


def get_assignment_service(
    session: Session = Depends(get_session),
) -> AssignmentService:
    """Provide an assignment service bound to the request session.

    Args:
        session: Session of the request.

    Returns:
        The assignment service.
    """
    return AssignmentService(
        assignment_repository=PatientAssignmentRepository(session),
        patient_repository=PatientRepository(session),
        session=session,
    )


# endregion