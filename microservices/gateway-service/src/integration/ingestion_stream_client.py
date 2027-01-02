"""INTEGRATION LAYER (INGESTION STREAM CLIENT)
    Description: Async NDJSON stream client for consuming live patient replay windows from Ingestion-Service.
    Responsibility: Opens authenticated internal HTTP streams and yields parsed JSON window payloads.
    Independence: Depends only on httpx and standard library types, never on FastAPI routes or WebSocket code.
"""

from __future__ import annotations

# region Import

# Standard library
import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

# Third party
import httpx

# endregion

# region Client Models


class IngestionStreamError(RuntimeError):
    """Raised when the internal ingestion stream fails or returns an invalid payload."""


@dataclass(frozen=True)
class IngestionStreamClient:
    """Async client for reading NDJSON streams from Ingestion-Service.

    Args:
        base_url: Base URL of the Ingestion-Service (for example `http://ingestion-service:8000`).
        internal_api_key: Shared internal key sent in the `X-Internal-Key` header.
        connect_timeout: Timeout in seconds for establishing the HTTP connection.
        read_timeout: Timeout in seconds between consecutive stream chunks or lines.
    """

    base_url: str
    internal_api_key: str
    connect_timeout: float = 5.0
    read_timeout: float | None = 30.0

    def __post_init__(self) -> None:
        """Normalize the configured base URL by removing trailing slashes.

        Raises:
            ValueError: Raised when `base_url` is empty after stripping.
        """
        normalized = self.base_url.strip().rstrip("/")
        if not normalized:
            raise ValueError("base_url must not be empty")
        object.__setattr__(self, "base_url", normalized)

    def stream_patient_windows(
        self,
        patient_id: uuid.UUID | str,
    ) -> AsyncIterator[dict[str, object]]:
        """Open the internal NDJSON stream for a patient and yield parsed payloads.

        Args:
            patient_id: Identifier of the patient whose replay stream is consumed.

        Returns:
            Async iterator yielding decoded JSON objects for each non-empty NDJSON line.

        Raises:
            IngestionStreamError: Raised when the internal key is missing, the HTTP response
                is non-2xx, or a stream line is not valid JSON.
        """
        return self._iter_windows(patient_id)

    async def _iter_windows(
        self,
        patient_id: uuid.UUID | str,
    ) -> AsyncIterator[dict[str, object]]:
        """Execute the streaming HTTP request and decode NDJSON lines.

        Args:
            patient_id: Identifier of the patient whose replay stream is consumed.

        Returns:
            Async iterator yielding decoded JSON objects.

        Raises:
            IngestionStreamError: Raised on missing key, transport/HTTP errors, or malformed JSON.
        """
        api_key = self.internal_api_key.strip()
        if not api_key:
            raise IngestionStreamError("INGESTION_INTERNAL_API_KEY is not configured")

        url = f"{self.base_url}/internal/streams/{patient_id}"
        headers = {
            "X-Internal-Key": api_key,
            "Accept": "application/x-ndjson",
        }
        timeout = httpx.Timeout(
            connect=self.connect_timeout,
            read=self.read_timeout,
            write=self.connect_timeout,
            pool=self.connect_timeout,
        )

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream("GET", url, headers=headers) as response:
                    if response.status_code >= 400:
                        body = (await response.aread()).decode("utf-8", errors="replace").strip()
                        raise IngestionStreamError(
                            f"Ingestion stream rejected request with HTTP {response.status_code}: {body}"
                        )

                    async for raw_line in response.aiter_lines():
                        line = raw_line.strip()
                        if not line:
                            continue
                        try:
                            payload = json.loads(line)
                        except json.JSONDecodeError as exc:
                            raise IngestionStreamError(
                                f"Invalid NDJSON payload from ingestion-service: {line!r}"
                            ) from exc

                        if not isinstance(payload, dict):
                            raise IngestionStreamError(
                                f"Expected JSON object in NDJSON stream, got {type(payload).__name__}"
                            )
                        yield payload
        except IngestionStreamError:
            raise
        except httpx.HTTPError as exc:
            raise IngestionStreamError(
                f"Failed to read ingestion stream for patient {patient_id}: {exc}"
            ) from exc

# endregion