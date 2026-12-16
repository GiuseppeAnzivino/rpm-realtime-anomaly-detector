"""API LAYER (RECORD ROUTES)
    Description: Dataset record endpoints of the Ingestion-Service microservice.
    Responsibility: Exposes record listing and background catalog seed trigger/status endpoints.
    Independence: Delegates the logic to the record service; errors are translated by the exception handlers.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
from fastapi import APIRouter, Depends

# Api layer
from api.dependencies import get_record_service
from api.schemas import DatasetRecordResponse, SeedProgressResponse

# Business layer
from business.services import RecordService

# endregion

router = APIRouter(prefix="/records", tags=["records"])

# region Routes


@router.get("", response_model=list[DatasetRecordResponse])
def list_records(
    service: RecordService = Depends(get_record_service),
) -> list[DatasetRecordResponse]:
    """List the records supported by the catalog.

    Args:
        service: Record service.

    Returns:
        The readable records with the data shown in the dropdown.
    """
    return [DatasetRecordResponse.from_record(record) for record in service.list_records()]


@router.post("/seed", response_model=SeedProgressResponse)
def start_seed(
    service: RecordService = Depends(get_record_service),
) -> SeedProgressResponse:
    """Start background catalog seeding.

    Args:
        service: Record service.

    Returns:
        Current seed progress snapshot.
    """
    return SeedProgressResponse.from_progress(service.start_seed())


@router.get("/seed", response_model=SeedProgressResponse)
def get_seed_status(
    service: RecordService = Depends(get_record_service),
) -> SeedProgressResponse:
    """Return the current catalog seeding progress.

    Args:
        service: Record service.

    Returns:
        Current seed progress snapshot.
    """
    return SeedProgressResponse.from_progress(service.get_seed_status())


# endregion