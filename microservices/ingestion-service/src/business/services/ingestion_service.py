"""BUSINESS SERVICES (INGESTION SERVICE)
    Description: Orchestrates patient metadata resolution, signal replay buffering, and Pub/Sub fan-out.
    Responsibility: Bridges repositories, PhysioNetStreamer, StreamBuffer, PubSubBroker, and replay tasks.
    Independence: Depends on business/integration/data/exceptions primitives; no HTTP framework coupling.
"""

from __future__ import annotations

# region Import

import asyncio
from collections.abc import Callable, Iterable
from dataclasses import dataclass
import threading
from typing import Any
import uuid

from sqlalchemy.orm import Session

from business.models.stream_window import BufferStatus, StreamWindow
from business.streaming.pubsub_broker import PubSubBroker, Subscription
from business.streaming.stream_buffer import StreamBuffer
from data.repositories.catalog_repository import CatalogRepository
from data.repositories.patient_assignment_repository import PatientAssignmentRepository
from data.repositories.patient_repository import PatientRepository
from integration.physionet_streamer import PhysioNetStreamer
from exceptions import PatientNotFoundError, StreamMetadataError, StreamStateError

# endregion

# region Models


@dataclass(frozen=True)
class ReplayStatus:
    """Snapshot of the background replay task and buffer state for a patient."""

    patient_id: uuid.UUID
    running: bool
    emitted_windows: int
    buffer: BufferStatus | None


# endregion

# region Service


class IngestionService:
    """Coordinates patient-scoped replay sessions across DB repositories and streaming engines."""

    _DATASET_SOURCE_TO_CODE: dict[str, str] = {
        "bidmc ppg and respiration": "bidmc",
        "bidmc": "bidmc",
    }

    def __init__(
        self,
        *,
        session_factory: Callable[[], Session],
        streamer: PhysioNetStreamer,
        broker: PubSubBroker,
    ) -> None:
        """Initialize the ingestion service.

        Args:
            session_factory: Factory returning a SQLAlchemy Session for short read boundaries.
            streamer: Integration client used to fetch raw signal payloads.
            broker: In-memory Pub/Sub broker for fan-out delivery.
        """
        self._session_factory = session_factory
        self._streamer = streamer
        self._broker = broker
        self._state_lock = threading.Lock()
        self._buffers: dict[uuid.UUID, StreamBuffer] = {}
        self._topics: dict[uuid.UUID, str] = {}
        self._tasks: dict[uuid.UUID, asyncio.Task[int]] = {}
        self._emitted: dict[uuid.UUID, int] = {}

    # region Buffer Setup

    def prepare_buffer(
        self,
        patient_id: uuid.UUID,
        *,
        clinician_id: uuid.UUID | None = None,
        window_size: int = 250,
        step: int = 50,
        allow_partial_tail: bool = False,
        reload: bool = False,
    ) -> StreamBuffer:
        """Fetch raw signals and create or reuse an in-memory StreamBuffer.

        Args:
            patient_id: Target simulated patient identifier.
            clinician_id: Optional clinician identifier for assignment enforcement.
            window_size: Samples per emitted StreamWindow.
            step: Sample advance between consecutive windows.
            allow_partial_tail: Whether to emit a shorter trailing window.
            reload: If True, forces re-fetching and recreating the buffer.

        Returns:
            Initialized StreamBuffer ready for replay.

        Raises:
            PatientNotFoundError: If the patient does not exist.
            StreamMetadataError: If assignment is missing or metadata is incomplete/invalid.
        """
        if not reload:
            with self._state_lock:
                cached = self._buffers.get(patient_id)
            if cached is not None:
                return cached

        dataset_code, record_id, sample_rate_hz, channels = self._resolve_metadata(
            patient_id,
            clinician_id,
        )
        pn_dir = self._map_dataset_to_code(dataset_code) or dataset_code.strip().lower()
        payload = self._streamer.fetch_signals(
            record_id,
            pn_dir,
            channels=channels,
        )

        buffer = StreamBuffer(
            record_id=record_id,
            pn_dir=pn_dir,
            sample_rate_hz=sample_rate_hz,
            channel_names=channels,
            window_size=window_size,
            step=step,
            allow_partial_tail=allow_partial_tail,
        )
        buffer.append(payload.signals)

        with self._state_lock:
            self._buffers[patient_id] = buffer
            self._topics[patient_id] = f"patient:{patient_id}:signals"
        return buffer

    # endregion

    # region Pub/Sub Subscriptions

    def subscribe(
        self,
        patient_id: uuid.UUID,
        *,
        clinician_id: uuid.UUID | None = None,
    ) -> Subscription:
        """Subscribe a consumer to the patient's Pub/Sub signal topic.

        Args:
            patient_id: Target simulated patient identifier.
            clinician_id: Optional clinician identifier verified against PatientAssignmentRepository.

        Returns:
            Active Subscription handle for receiving windows.

        Raises:
            StreamMetadataError: If clinician_id is provided and not assigned to patient_id.
        """
        if clinician_id is not None:
            with self._session_factory() as session:
                self._verify_assignment(session, patient_id, clinician_id)
        return self._broker.subscribe(self._topic_for(patient_id))

    def unsubscribe(self, subscription: Subscription) -> None:
        """Detach and close a subscriber handle.

        Args:
            subscription: Active subscription to remove.
        """
        self._broker.unsubscribe(subscription)

    # endregion

    # region Replay Execution

    def step_replay(self, patient_id: uuid.UUID) -> tuple[StreamWindow | None, int]:
        """Advance one sliding window and publish it to Pub/Sub subscribers.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            Tuple of (emitted_window, delivered_count).

        Raises:
            StreamStateError: If no buffer has been prepared for patient_id.
        """
        buffer = self._require_buffer(patient_id)
        window = buffer.next_window()
        if window is None:
            return None, 0
        delivered = self._broker.publish(self._topic_for(patient_id), window)
        return window, delivered

    async def replay_async(
        self,
        patient_id: uuid.UUID,
        *,
        interval_seconds: float = 0.2,
        max_windows: int | None = None,
    ) -> int:
        """Drive replay on a worker thread without blocking the asyncio event loop.

        Args:
            patient_id: Target simulated patient identifier.
            interval_seconds: Delay between emitted windows.
            max_windows: Optional cap on emitted windows.

        Returns:
            Total number of windows emitted.

        Raises:
            StreamStateError: If no buffer has been prepared for patient_id.
        """
        emitted = 0
        while max_windows is None or emitted < max_windows:
            window, _ = await asyncio.to_thread(self.step_replay, patient_id)
            if window is None:
                break
            emitted += 1
            with self._state_lock:
                self._emitted[patient_id] = emitted
            if interval_seconds > 0:
                await asyncio.sleep(interval_seconds)
        return emitted

    async def start_replay(
        self,
        patient_id: uuid.UUID,
        *,
        clinician_id: uuid.UUID | None = None,
        window_size: int = 250,
        step: int = 50,
        allow_partial_tail: bool = False,
        reload: bool = False,
        interval_seconds: float = 0.2,
        max_windows: int | None = None,
    ) -> ReplayStatus:
        """Prepare the buffer if needed and start a non-duplicate background replay task.

        Args:
            patient_id: Target simulated patient identifier.
            clinician_id: Optional clinician identifier for assignment enforcement.
            window_size: Samples per emitted StreamWindow.
            step: Sample advance between consecutive windows.
            allow_partial_tail: Whether to emit a shorter trailing window.
            reload: If True, forces re-fetching and recreating the buffer.
            interval_seconds: Delay between emitted windows.
            max_windows: Optional cap on emitted windows.

        Returns:
            ReplayStatus snapshot after starting or reusing the active task.

        Raises:
            PatientNotFoundError: If the patient does not exist.
            StreamMetadataError: If assignment is missing or metadata is incomplete/invalid.
        """
        if self._is_running(patient_id):
            return self.get_replay_status(patient_id)

        await asyncio.to_thread(
            lambda: self.prepare_buffer(
                patient_id,
                clinician_id=clinician_id,
                window_size=window_size,
                step=step,
                allow_partial_tail=allow_partial_tail,
                reload=reload,
            )
        )

        with self._state_lock:
            task = self._tasks.get(patient_id)
            if task is not None and not task.done():
                return self._status_locked(patient_id)

            self._emitted[patient_id] = 0
            task = asyncio.create_task(
                self.replay_async(
                    patient_id,
                    interval_seconds=interval_seconds,
                    max_windows=max_windows,
                ),
                name=f"replay:{patient_id}",
            )
            self._tasks[patient_id] = task
            return self._status_locked(patient_id)

    async def stop_replay(self, patient_id: uuid.UUID) -> ReplayStatus:
        """Cancel an active background replay task for a patient, if running.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            ReplayStatus snapshot after stopping the task.
        """
        with self._state_lock:
            task = self._tasks.pop(patient_id, None)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        return self.get_replay_status(patient_id)

    def get_replay_status(self, patient_id: uuid.UUID) -> ReplayStatus:
        """Return current task running state, emitted count, and buffer metrics.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            ReplayStatus snapshot for the patient.
        """
        with self._state_lock:
            return self._status_locked(patient_id)

    def buffer_status(self, patient_id: uuid.UUID) -> BufferStatus:
        """Return current buffer cursor and exhaustion metrics.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            BufferStatus snapshot for the patient's stream buffer.

        Raises:
            StreamStateError: If no buffer has been prepared for patient_id.
        """
        return self._require_buffer(patient_id).status()

    # endregion

    # region Helpers

    def _is_running(self, patient_id: uuid.UUID) -> bool:
        """Check whether a background replay task is currently active for a patient.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            True if a task exists and has not finished yet, False otherwise.
        """
        with self._state_lock:
            task = self._tasks.get(patient_id)
            return task is not None and not task.done()

    def _status_locked(self, patient_id: uuid.UUID) -> ReplayStatus:
        """Build a ReplayStatus snapshot assuming `_state_lock` is already held.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            ReplayStatus reflecting the current task, emitted counter, and buffer state.
        """
        task = self._tasks.get(patient_id)
        running = task is not None and not task.done()
        buffer = self._buffers.get(patient_id)
        return ReplayStatus(
            patient_id=patient_id,
            running=running,
            emitted_windows=self._emitted.get(patient_id, 0),
            buffer=buffer.status() if buffer is not None else None,
        )

    def _require_buffer(self, patient_id: uuid.UUID) -> StreamBuffer:
        """Retrieve the prepared StreamBuffer for a patient or raise if missing.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            The active StreamBuffer registered for patient_id.

        Raises:
            StreamStateError: If no buffer has been prepared for patient_id.
        """
        with self._state_lock:
            buffer = self._buffers.get(patient_id)
        if buffer is None:
            raise StreamStateError(f"No stream buffer prepared for patient {patient_id}.")
        return buffer

    def _topic_for(self, patient_id: uuid.UUID) -> str:
        """Return the Pub/Sub topic name for a patient, falling back to the default format.

        Args:
            patient_id: Target simulated patient identifier.

        Returns:
            Topic string used to publish and subscribe signal windows.
        """
        with self._state_lock:
            return self._topics.get(patient_id, f"patient:{patient_id}:signals")

    def _verify_assignment(
        self,
        session: Session,
        patient_id: uuid.UUID,
        clinician_id: uuid.UUID | None,
    ) -> None:
        """Verify that a clinician is assigned to a patient when clinician_id is provided.

        Args:
            session: Active SQLAlchemy session used to query assignments.
            patient_id: Target simulated patient identifier.
            clinician_id: Optional clinician identifier to validate.

        Raises:
            StreamMetadataError: If clinician_id is not assigned to patient_id.
        """
        if clinician_id is None:
            return
        if not PatientAssignmentRepository(session).exists(patient_id, clinician_id):
            raise StreamMetadataError(
                f"Clinician {clinician_id} is not assigned to patient {patient_id}."
            )

    @staticmethod
    def _normalize_optional_str(value: object, *, lower: bool = False) -> str | None:
        """Trim and optionally lowercase a value if it is a non-empty string.

        Args:
            value: Candidate value to normalize.
            lower: If True, converts the trimmed string to lowercase.

        Returns:
            Normalized string, or None if missing, non-string, or blank.
        """
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        return cleaned.lower() if lower else cleaned

    @classmethod
    def _map_dataset_to_code(cls, value: object) -> str | None:
        """Map a dataset source label or code to its canonical PhysioNet directory code.

        Args:
            value: Raw dataset name or code.

        Returns:
            Canonical dataset code, or None if the input cannot be normalized.
        """
        normalized = cls._normalize_optional_str(value, lower=True)
        if not normalized:
            return None
        return cls._DATASET_SOURCE_TO_CODE.get(normalized, normalized)

    @staticmethod
    def _extract_channels(raw_signals: Iterable[Any] | None) -> tuple[str, ...]:
        """Extract ordered channel code strings from ORM entities, dicts, or primitives.

        Args:
            raw_signals: Iterable of signal descriptors, or None.

        Returns:
            Tuple of non-empty trimmed channel names.
        """
        if not raw_signals:
            return ()
        channels: list[str] = []
        for item in raw_signals:
            if isinstance(item, dict):
                code = (
                    item.get("channel_code")
                    or item.get("code")
                    or item.get("name")
                    or item.get("signal")
                    or item.get("channel")
                )
            else:
                code = (
                    getattr(item, "channel_code", None)
                    or getattr(item, "signal_code", None)
                    or getattr(item, "channel_name", None)
                    or getattr(item, "code", None)
                    or getattr(item, "name", None)
                    or getattr(item, "signal", None)
                    or getattr(item, "label", None)
                )
                if code is None and not item.__class__.__module__.startswith("data.models."):
                    code = item
            if code is not None:
                text = str(code).strip()
                if text:
                    channels.append(text)
        return tuple(channels)

    def _resolve_metadata(
        self,
        patient_id: uuid.UUID,
        clinician_id: uuid.UUID | None,
    ) -> tuple[str, str, float, tuple[str, ...]]:
        """Resolve dataset code, record ID, sample rate, and channels for a patient.

        Checks the patient record first and falls back to the catalog repository when
        metadata is missing or incomplete.

        Args:
            patient_id: Target simulated patient identifier.
            clinician_id: Optional clinician identifier for assignment enforcement.

        Returns:
            Tuple of (dataset_code, record_id, sample_rate_hz, channels).

        Raises:
            PatientNotFoundError: If no patient exists with patient_id.
            StreamMetadataError: If assignment fails or required metadata is missing/invalid.
        """
        with self._session_factory() as session:
            patient = PatientRepository(session).get_by_id(patient_id)
            if patient is None:
                raise PatientNotFoundError(f"Patient {patient_id} not found.")

            self._verify_assignment(session, patient_id, clinician_id)

            dataset_code = (
                self._normalize_optional_str(getattr(patient, "dataset_code", None), lower=True)
                or self._map_dataset_to_code(getattr(patient, "dataset_source", None))
            )
            record_id = (
                self._normalize_optional_str(getattr(patient, "record_id", None))
                or self._normalize_optional_str(getattr(patient, "source_record", None))
            )
            raw_rate = getattr(patient, "sample_rate_hz", None)
            sample_rate_hz = float(raw_rate) if raw_rate is not None else None
            channels = self._extract_channels(getattr(patient, "signals", None))

            catalog_lookup_attempted = False
            record = None

            if not (dataset_code and record_id and sample_rate_hz and channels):
                catalog = CatalogRepository(session)
                catalog_lookup_attempted = True
                if dataset_code and record_id:
                    record = catalog.get_by_dataset_and_record(dataset_code, record_id)
                if record is None and record_id:
                    record = catalog.get_by_record_id(record_id)

                if record is not None:
                    record_dataset = (
                        self._normalize_optional_str(
                            getattr(record, "dataset_code", None),
                            lower=True,
                        )
                        or self._map_dataset_to_code(getattr(record, "dataset_source", None))
                    )
                    if record_dataset:
                        dataset_code = record_dataset
                    record_id = (
                        record_id
                        or self._normalize_optional_str(getattr(record, "record_id", None))
                        or self._normalize_optional_str(getattr(record, "source_record", None))
                    )
                    rec_rate = (
                        getattr(record, "sample_rate_hz", None)
                        if getattr(record, "sample_rate_hz", None) is not None
                        else getattr(record, "sampling_rate_hz", None)
                    )
                    if (sample_rate_hz is None or sample_rate_hz <= 0) and rec_rate is not None:
                        sample_rate_hz = float(rec_rate)
                    if not channels:
                        channels = self._extract_channels(
                            getattr(record, "signals", None)
                            or getattr(record, "available_signals", None)
                        )

        if not dataset_code or not record_id:
            if catalog_lookup_attempted and record is None:
                raise StreamMetadataError(
                    f"Catalog record not found or metadata incomplete for patient {patient_id}."
                )
            raise StreamMetadataError(f"Incomplete dataset/record metadata for patient {patient_id}.")

        if sample_rate_hz is None or sample_rate_hz <= 0:
            if catalog_lookup_attempted and record is None:
                raise StreamMetadataError(
                    f"Catalog record not found for patient {patient_id}; sample rate unavailable."
                )
            raise StreamMetadataError(f"Invalid sample rate for patient {patient_id}.")

        if not channels:
            raise StreamMetadataError(f"No signal channels available for patient {patient_id}.")

        return dataset_code, record_id, float(sample_rate_hz), channels

    # endregion


# endregion