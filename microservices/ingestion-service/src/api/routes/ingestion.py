"""API LAYER (INGESTION ROUTES)
    Description: Signal replay control and status endpoints of the Ingestion-Service microservice.
    Responsibility: Exposes start, stop, and status operations for patient-scoped replay tasks.
    Independence: Delegates orchestration to IngestionService; errors are translated by exception handlers.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import uuid

# Third party
from fastapi import APIRouter, Body, Depends

# Api layer
from api.dependencies import get_ingestion_service
from api.schemas import IngestionStartRequest, ReplayStatusResponse

# Business layer
from business.services.ingestion_service import IngestionService

# endregion

router = APIRouter(prefix="/ingestions", tags=["ingestions"])

# region Replay Control


@router.post("/{patient_id}/start", response_model=ReplayStatusResponse)
async def start_replay(
    patient_id: uuid.UUID,
    payload: IngestionStartRequest | None = Body(default=None),
    service: IngestionService = Depends(get_ingestion_service),
) -> ReplayStatusResponse:
    """Prepare the signal buffer if needed and start background replay.

    Args:
        patient_id: Target simulated patient identifier.
        payload: Optional replay configuration overrides.
        service: Ingestion service resolved via dependency injection.

    Returns:
        Current replay status snapshot after starting or reusing the task.
    """
    request = payload or IngestionStartRequest()
    status = await service.start_replay(
        patient_id,
        clinician_id=request.clinician_id,
        window_size=request.window_size,
        step=request.step,
        allow_partial_tail=request.allow_partial_tail,
        reload=request.reload,
        interval_seconds=request.interval_seconds,
        max_windows=request.max_windows,
    )
    return ReplayStatusResponse.model_validate(status)


@router.post("/{patient_id}/stop", response_model=ReplayStatusResponse)
async def stop_replay(
    patient_id: uuid.UUID,
    service: IngestionService = Depends(get_ingestion_service),
) -> ReplayStatusResponse:
    """Stop an active background replay task for a patient.

    Args:
        patient_id: Target simulated patient identifier.
        service: Ingestion service resolved via dependency injection.

    Returns:
        Updated replay status snapshot.
    """
    status = await service.stop_replay(patient_id)
    return ReplayStatusResponse.model_validate(status)


@router.get("/{patient_id}/status", response_model=ReplayStatusResponse)
def get_replay_status(
    patient_id: uuid.UUID,
    service: IngestionService = Depends(get_ingestion_service),
) -> ReplayStatusResponse:
    """Return the current replay task and buffer status for a patient.

    Args:
        patient_id: Target simulated patient identifier.
        service: Ingestion service resolved via dependency injection.

    Returns:
        Current replay status snapshot.
    """
    status = service.get_replay_status(patient_id)
    return ReplayStatusResponse.model_validate(status)


# endregion