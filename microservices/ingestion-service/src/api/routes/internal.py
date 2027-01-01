"""API LAYER (INTERNAL)
    Description: Internal HTTP streaming endpoints of the Ingestion-Service microservice.
    Responsibility: Exposes live replay windows in NDJSON format for authenticated internal consumers.
    Independence: Depends on service subscriptions and environment configuration, never on gateway or frontend code.
"""

from __future__ import annotations

#region Import

# Standard library
import asyncio
import hmac
import json
import os
import uuid
from typing import Any

# Third party
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

# API layer
from api.dependencies import get_ingestion_service

# Business layer
from business.models import StreamWindow
from business.services.ingestion_service import IngestionService

#endregion

#region Router

router = APIRouter(prefix="/internal", tags=["internal"])

#endregion

#region Auth & Serialization Helpers

def _verify_internal_key(x_internal_key: str | None) -> None:
    """Validate the shared service-to-service key using constant-time comparison.

    Args:
        x_internal_key: Shared internal authentication key from the request header.

    Returns:
        None.

    Raises:
        HTTPException: Raised with status 401 when the internal key is missing or invalid.
    """
    expected = os.environ.get("INTERNAL_API_KEY", "")
    if (
        not expected
        or x_internal_key is None
        or not hmac.compare_digest(x_internal_key.encode(), expected.encode())
    ):
        raise HTTPException(status_code=401, detail="Invalid internal key")


def _serialize_window(window: Any) -> Any:
    """Convert a replay window snapshot into a JSON-serializable structure.

    Args:
        window: StreamWindow instance, Pydantic model, or generic payload.

    Returns:
        JSON-compatible dictionary or primitive payload.
    """
    if isinstance(window, StreamWindow):
        signals = window.signals
        serialized_signals = (
            signals.tolist() if hasattr(signals, "tolist") else list(signals)
        )
        return {
            "record_id": window.record_id,
            "pn_dir": window.pn_dir,
            "sample_rate_hz": window.sample_rate_hz,
            "channel_names": list(window.channel_names),
            "start_sample": window.start_sample,
            "end_sample": window.end_sample,
            "signals": serialized_signals,
            "is_final": window.is_final,
        }
    if hasattr(window, "model_dump"):
        return window.model_dump(mode="json")
    return window

#endregion

#region Stream Endpoint

@router.get("/streams/{patient_id}")
async def stream_patient_windows(
    patient_id: uuid.UUID,
    request: Request,
    service: IngestionService = Depends(get_ingestion_service),
    x_internal_key: str | None = Header(default=None),
) -> StreamingResponse:
    """Stream replay windows for a patient as newline-delimited JSON (NDJSON).

    Args:
        patient_id: Identifier of the patient whose replay stream is requested.
        request: Incoming FastAPI request used to inspect client disconnect state.
        service: Ingestion service instance managing subscriptions and background replays.
        x_internal_key: Shared internal authentication key from the request header.

    Returns:
        StreamingResponse yielding one JSON-encoded window object per line.

    Raises:
        HTTPException: Raised with status 401 when the internal key is missing or invalid.
    """
    _verify_internal_key(x_internal_key)

    subscription = service.subscribe(patient_id)

    async def event_generator():
        """Yield NDJSON-encoded window events until the consumer disconnects.

        Args:
            None.

        Returns:
            AsyncGenerator yielding newline-delimited JSON strings.

        Raises:
            Exception: Propagates unexpected stream or serialization errors after unsubscribing.
        """
        try:
            while True:
                if await request.is_disconnected():
                    break
                if subscription.closed:
                    break

                window = subscription.poll()
                if window is None:
                    await asyncio.sleep(0.25)
                    continue

                payload = {
                    "type": "window",
                    "patient_id": str(patient_id),
                    "window": _serialize_window(window),
                }
                yield json.dumps(payload, allow_nan=False) + "\n"
        finally:
            service.unsubscribe(subscription)

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")

#endregion