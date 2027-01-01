"""API LAYER (EXCEPTION HANDLERS)
    Description: Translation of the application exceptions into HTTP responses.
    Responsibility: Maps domain, catalog, data-layer, and ingestion exceptions to HTTP status codes without leaking internal details.
    Independence: Depends only on FastAPI and on the application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

# Application exceptions
from exceptions import (
    DataLayerError,
    DatasetRecordNotFoundError,
    DatasetUnreadableError,
    DuplicateAssignmentError,
    DuplicatePatientError,
    IngestionError,
    InvalidSignalSelectionError,
    PatientNotFoundError,
    PubSubDeliveryError,
    StreamMetadataError,
    StreamStateError,
    UpstreamFetchError,
    UpstreamRateLimitError,
)

# endregion

# region Handlers


def _build_handler(status_code: int, detail: str | None = None):
    """Build a handler that answers with a fixed status and detail.

    Args:
        status_code: HTTP status of the response.
        detail: Fixed message; when None the message of the exception is used.

    Returns:
        An async exception handler.
    """

    async def handler(_request: Request, error: Exception) -> JSONResponse:
        return JSONResponse(status_code=status_code, content={"detail": detail or str(error)})

    return handler


def register_exception_handlers(app: FastAPI) -> None:
    """Register the handlers of the application exceptions.

    Args:
        app: Application to configure.
    """
    app.add_exception_handler(DatasetRecordNotFoundError, _build_handler(404, "Dataset record not found"))
    app.add_exception_handler(PatientNotFoundError, _build_handler(404, "Patient not found"))
    app.add_exception_handler(DatasetUnreadableError, _build_handler(503, "Dataset record unavailable"))
    app.add_exception_handler(InvalidSignalSelectionError, _build_handler(422))
    app.add_exception_handler(StreamMetadataError, _build_handler(422))
    app.add_exception_handler(DuplicateAssignmentError, _build_handler(409, "This patient is already assigned to the selected clinician"))
    app.add_exception_handler(DuplicatePatientError, _build_handler(409, "A patient with this label already exists"))
    app.add_exception_handler(StreamStateError, _build_handler(409))
    app.add_exception_handler(UpstreamRateLimitError, _build_handler(429, "Upstream signal provider rate limit reached"))
    app.add_exception_handler(UpstreamFetchError, _build_handler(502, "Failed to fetch upstream signal data"))
    app.add_exception_handler(PubSubDeliveryError, _build_handler(503, "Signal pub/sub delivery unavailable"))
    app.add_exception_handler(IngestionError, _build_handler(500, "Ingestion operation failed"))
    app.add_exception_handler(DataLayerError, _build_handler(500, "Database operation failed"))

# endregion