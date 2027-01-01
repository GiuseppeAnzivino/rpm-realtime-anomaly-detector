"""BUSINESS LAYER (INGESTION STREAM HUB)
    Description: Coordinates shared NDJSON ingestion streams and WebSocket fan-out per patient.
    Responsibility: Deduplicates upstream stream subscriptions and broadcasts payloads to active listeners.
    Independence: Depends on integration stream clients and asyncio primitives, never on FastAPI routes.
"""

from __future__ import annotations

# region Import

# Standard library
import asyncio
import contextlib
import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

# Integration layer
from integration.ingestion_stream_client import (
    IngestionStreamClient,
    IngestionStreamError,
)

# endregion

logger = logging.getLogger(__name__)


@dataclass
class _PatientChannel:
    """Active fan-out channel for a single patient's NDJSON stream."""

    subscribers: set[asyncio.Queue[dict[str, object]]] = field(default_factory=set)
    task: asyncio.Task[None] | None = None


class IngestionStreamHub:
    """Manages per-patient upstream stream tasks and fan-out queues.

    Args:
        client: Stream client used to open authenticated NDJSON connections.
        queue_maxsize: Maximum buffered events per subscriber before dropping oldest/newest.
        reconnect_delay: Base delay in seconds before retrying after a stream error.
    """

    def __init__(
        self,
        client: IngestionStreamClient,
        queue_maxsize: int = 256,
        reconnect_delay: float = 1.0,
    ) -> None:
        self._client = client
        self._queue_maxsize = queue_maxsize
        self._reconnect_delay = reconnect_delay
        self._channels: dict[uuid.UUID, _PatientChannel] = {}
        self._lock = asyncio.Lock()
        self._closed = False

    @contextlib.asynccontextmanager
    async def subscribe(
        self,
        patient_id: uuid.UUID,
    ) -> AsyncIterator[asyncio.Queue[dict[str, object]]]:
        """Register a subscriber queue for a patient stream and clean up on exit.

        Args:
            patient_id: Identifier of the patient whose stream is observed.

        Returns:
            Async context manager yielding a bounded queue of decoded window payloads.

        Raises:
            RuntimeError: Raised if the hub has already been shut down.
        """
        queue: asyncio.Queue[dict[str, object]] = asyncio.Queue(
            maxsize=self._queue_maxsize
        )

        async with self._lock:
            if self._closed:
                raise RuntimeError("IngestionStreamHub is closed")

            channel = self._channels.setdefault(patient_id, _PatientChannel())
            channel.subscribers.add(queue)

            if channel.task is None or channel.task.done():
                channel.task = asyncio.create_task(
                    self._run_channel(patient_id, channel),
                    name=f"ingestion-stream-{patient_id}",
                )

        try:
            yield queue
        finally:
            await self._unsubscribe(patient_id, queue)

    async def close(self) -> None:
        """Cancel all active upstream stream tasks and clear subscriber channels.
        """
        async with self._lock:
            self._closed = True
            tasks = [
                ch.task
                for ch in self._channels.values()
                if ch.task is not None and not ch.task.done()
            ]
            self._channels.clear()

        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _unsubscribe(
        self,
        patient_id: uuid.UUID,
        queue: asyncio.Queue[dict[str, object]],
    ) -> None:
        """Remove a subscriber and stop the upstream task if no listeners remain.

        Args:
            patient_id: Identifier of the patient stream.
            queue: Subscriber queue to detach.
        """
        task_to_cancel: asyncio.Task[None] | None = None

        async with self._lock:
            channel = self._channels.get(patient_id)
            if channel is None:
                return
            channel.subscribers.discard(queue)
            if not channel.subscribers:
                task_to_cancel = channel.task
                self._channels.pop(patient_id, None)

        if task_to_cancel is not None and not task_to_cancel.done():
            task_to_cancel.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task_to_cancel

    async def _run_channel(
        self,
        patient_id: uuid.UUID,
        channel: _PatientChannel,
    ) -> None:
        """Consume NDJSON windows and broadcast them to channel subscribers.

        Args:
            patient_id: Identifier of the patient stream.
            channel: Channel holding active subscriber queues.
        """
        delay = self._reconnect_delay
        try:
            while True:
                try:
                    async for payload in self._client.stream_patient_windows(patient_id):
                        delay = self._reconnect_delay
                        self._broadcast(channel, payload)
                except asyncio.CancelledError:
                    raise
                except IngestionStreamError as exc:
                    logger.warning(
                        "Ingestion stream error for patient %s: %s",
                        patient_id,
                        exc,
                    )
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, 10.0)
        finally:
            async with self._lock:
                current = self._channels.get(patient_id)
                if current is channel and not current.subscribers:
                    self._channels.pop(patient_id, None)

    def _broadcast(
        self,
        channel: _PatientChannel,
        payload: dict[str, object],
    ) -> None:
        """Push a payload into every subscriber queue without blocking.

        Args:
            channel: Channel containing active subscriber queues.
            payload: Decoded JSON message to send.
        """
        for queue in list(channel.subscribers):
            if queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(payload)