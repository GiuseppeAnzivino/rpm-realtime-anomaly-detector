"""API LAYER (DEPENDENCIES)
    Description: FastAPI dependencies of the Ingestion-Service routes.
    Responsibility: Provides a database session per request, the dataset catalog, the record service, the patient service, and the assignment service.
    Independence: Reads the session factory, catalog, and record service from the application state, set by the composition root.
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
    DatasetCatalog,
    PatientService,
    RecordService,
)

# Data layer
from data.repositories import PatientAssignmentRepository, PatientRepository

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


def get_catalog(request: Request) -> DatasetCatalog:
    """Provide the dataset catalog of the application.

    Args:
        request: Current request.

    Returns:
        The catalog stored in the application state.
    """
    return request.app.state.catalog


def get_record_service(request: Request) -> RecordService:
    """Provide the record service of the application.

    Args:
        request: Current request.

    Returns:
        The record service stored in the application state.
    """
    return request.app.state.record_service


def get_patient_service(
    session: Session = Depends(get_session),
    catalog: DatasetCatalog = Depends(get_catalog),
) -> PatientService:
    """Provide a patient service bound to the request session.

    Args:
        session: Session of the request.
        catalog: Dataset catalog.

    Returns:
        The patient service.
    """
    return PatientService(PatientRepository(session), catalog, session)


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