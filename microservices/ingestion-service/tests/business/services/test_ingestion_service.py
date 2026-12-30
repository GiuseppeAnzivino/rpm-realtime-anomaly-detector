"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for IngestionService orchestration and background replay tasks.
    Responsibility: Verifies metadata resolution, dataset code mapping, channel extraction
    (dicts, ORM models, plain objects, strings), assignment checks on prepare/subscribe,
    catalog fallback, StreamBuffer caching/reload, Pub/Sub fan-out, step_replay, replay_async,
    start_replay/stop_replay/get_replay_status lifecycle, and StreamStateError/StreamMetadataError handling.
    Independence: Uses conftest api_session_factory (SQLite in-memory), real repository classes,
    monkeypatched PhysioNetStreamer.fetch_signals, and in-memory PubSubBroker.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import asyncio
from types import SimpleNamespace
import uuid

# Third party
import numpy as np
import pytest

# Business models & streaming
from business.models.stream_window import BufferStatus, StreamWindow
from business.services.ingestion_service import IngestionService, ReplayStatus
from business.streaming.pubsub_broker import PubSubBroker

# Data layer
from data.models import DatasetCatalogRecord, Patient, PatientAssignment, PatientSignal
from data.repositories.patient_repository import PatientRepository

# Integration layer
from integration.physionet_streamer import PhysioNetStreamer

# Application exceptions
from exceptions import PatientNotFoundError, StreamMetadataError, StreamStateError

# endregion

# region Fixtures


@pytest.fixture(name="ingestion_env")
def fixture_ingestion_env(api_session_factory, monkeypatch: pytest.MonkeyPatch):
    """Provide IngestionService backed by SQLite in-memory DB, broker, and patched streamer."""
    patient_id = uuid.uuid4()
    clinician_id = uuid.uuid4()

    with api_session_factory() as db:
        db.add(
            Patient(
                patient_id=patient_id,
                label="Patient 100",
                dataset_source="MITDB",
                source_record="100",
                signals=[
                    PatientSignal(channel_code="MLII"),
                    PatientSignal(channel_code="V5"),
                ],
            )
        )
        db.add(
            PatientAssignment(
                patient_id=patient_id,
                clinician_id=clinician_id,
            )
        )
        db.add(
            DatasetCatalogRecord(
                dataset_code="mitdb",
                dataset_name="MIT-BIH Arrhythmia",
                record_id="100",
                sample_rate_hz=360.0,
                sample_count=650000,
                signals=[
                    {"code": "MLII", "unit": "mV"},
                    {"code": "V5", "unit": "mV"},
                ],
            )
        )
        db.commit()

    metadata_overrides: dict[uuid.UUID, SimpleNamespace] = {
        patient_id: SimpleNamespace(
            dataset_code="MITDB",
            record_id="100",
            sample_rate_hz=360.0,
            signals=("MLII", "V5"),
        )
    }

    original_get_by_id = PatientRepository.get_by_id

    def fake_get_by_id(self, pid):
        patient = original_get_by_id(self, pid)
        if patient is None:
            return None
        override = metadata_overrides.get(pid)
        if override is None:
            return patient
        return SimpleNamespace(
            patient_id=patient.patient_id,
            dataset_code=override.dataset_code,
            record_id=override.record_id,
            sample_rate_hz=override.sample_rate_hz,
            signals=override.signals,
        )

    monkeypatch.setattr(PatientRepository, "get_by_id", fake_get_by_id)

    calls: list[tuple[str, str, tuple[str, ...] | None]] = []
    signal_store = {"signals": np.arange(20, dtype=np.float32).reshape(10, 2)}

    def fake_fetch_signals(self, record_id: str, pn_dir: str, *, channels=None, **_kwargs):
        calls.append((record_id, pn_dir, channels))
        arr = signal_store["signals"].copy()
        if channels:
            arr = arr[:, : len(channels)]
        return SimpleNamespace(signals=arr)

    monkeypatch.setattr(PhysioNetStreamer, "fetch_signals", fake_fetch_signals)

    streamer = PhysioNetStreamer()
    broker = PubSubBroker(default_queue_maxlen=16)
    service = IngestionService(
        session_factory=api_session_factory,
        streamer=streamer,
        broker=broker,
    )

    try:
        yield {
            "service": service,
            "session_factory": api_session_factory,
            "patient_id": patient_id,
            "clinician_id": clinician_id,
            "metadata_overrides": metadata_overrides,
            "calls": calls,
            "signal_store": signal_store,
            "broker": broker,
        }
    finally:
        broker.close()


# endregion

# region Helper Unit Tests


def test_map_dataset_to_code_and_extract_channels():
    """Verify dataset mapping and channel extraction across dicts, ORM objects, and strings."""
    assert IngestionService._map_dataset_to_code("BIDMC PPG and Respiration") == "bidmc"
    assert IngestionService._map_dataset_to_code("  BIDMC ") == "bidmc"
    assert IngestionService._map_dataset_to_code("MITDB") == "mitdb"
    assert IngestionService._map_dataset_to_code("   ") is None
    assert IngestionService._map_dataset_to_code(None) is None

    # Empty ORM-like model in data.models.* must not fall back to str(item)
    empty_orm_signal = PatientSignal(channel_code="")

    raw_signals = [
        {"channel_code": " MLII "},
        {"code": " II "},
        {"name": "PLETH"},
        {"signal": "AVR"},
        {"channel": "RESP"},
        PatientSignal(channel_code="V5"),
        SimpleNamespace(signal_code="V1"),
        SimpleNamespace(channel_name="V2"),
        SimpleNamespace(code="V3"),
        SimpleNamespace(name="V4"),
        SimpleNamespace(signal="V6"),
        SimpleNamespace(label="AVF"),
        " AVL ",
        "",
        {"code": ""},
        empty_orm_signal,
    ]
    assert IngestionService._extract_channels(raw_signals) == (
        "MLII",
        "II",
        "PLETH",
        "AVR",
        "RESP",
        "V5",
        "V1",
        "V2",
        "V3",
        "V4",
        "V6",
        "AVF",
        "AVL",
    )
    assert IngestionService._extract_channels(None) == ()
    assert IngestionService._extract_channels([]) == ()


# endregion

# region Buffer Preparation & Metadata Tests


def test_prepare_buffer_creates_caches_and_reuses_unless_reload(ingestion_env):
    """Verify prepare_buffer caches StreamBuffer and recreates it only when reload=True."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]
    calls = ingestion_env["calls"]

    buf1 = service.prepare_buffer(patient_id, window_size=4, step=2)
    buf2 = service.prepare_buffer(patient_id, window_size=4, step=2)
    buf3 = service.prepare_buffer(patient_id, window_size=4, step=2, reload=True)

    assert buf1 is buf2
    assert buf3 is not buf1
    assert calls == [
        ("100", "mitdb", ("MLII", "V5")),
        ("100", "mitdb", ("MLII", "V5")),
    ]


def test_prepare_buffer_raises_patient_not_found(ingestion_env):
    """Verify PatientNotFoundError is raised when the patient does not exist."""
    service: IngestionService = ingestion_env["service"]

    with pytest.raises(PatientNotFoundError, match="not found"):
        service.prepare_buffer(uuid.uuid4())


def test_prepare_buffer_enforces_assignment_and_raises_metadata_error(ingestion_env):
    """Verify StreamMetadataError when clinician is not assigned to the patient."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]

    with pytest.raises(StreamMetadataError, match="not assigned"):
        service.prepare_buffer(patient_id, clinician_id=uuid.uuid4())


def test_prepare_buffer_applies_catalog_fallback_and_normalizes_pn_dir(ingestion_env):
    """Verify missing metadata falls back to CatalogRepository and pn_dir is normalized."""
    service: IngestionService = ingestion_env["service"]
    session_factory = ingestion_env["session_factory"]
    metadata_overrides = ingestion_env["metadata_overrides"]
    calls = ingestion_env["calls"]
    signal_store = ingestion_env["signal_store"]

    fallback_patient_id = uuid.uuid4()
    with session_factory() as db:
        db.add(
            Patient(
                patient_id=fallback_patient_id,
                label="Fallback Patient",
                dataset_source="BIDMC PPG and Respiration",
                source_record="bidmc01",
                signals=[],
            )
        )
        db.add(
            DatasetCatalogRecord(
                dataset_code="bidmc",
                dataset_name="BIDMC PPG and Respiration",
                record_id="bidmc01",
                sample_rate_hz=125.0,
                sample_count=6,
                signals=[
                    {"code": "II", "unit": "mV"},
                    {"code": "PLETH", "unit": "nu"},
                    {"code": "AVR", "unit": "mV"},
                ],
            )
        )
        db.commit()

    metadata_overrides[fallback_patient_id] = SimpleNamespace(
        dataset_code="  BIDMC ",
        record_id="bidmc01",
        sample_rate_hz=None,
        signals=(),
    )

    signal_store["signals"] = np.zeros((6, 3), dtype=np.float32)
    buf = service.prepare_buffer(fallback_patient_id, window_size=3, step=3)

    assert calls == [("bidmc01", "bidmc", ("II", "PLETH", "AVR"))]
    status = buf.status()
    assert isinstance(status, BufferStatus)
    assert status.window_size == 3
    assert status.total_samples == 6


@pytest.mark.parametrize(
    ("dataset_code", "record_id", "sample_rate_hz", "signals"),
    [
        (None, "missing_rec", 360.0, ("MLII",)),
        ("MITDB", None, 360.0, ("MLII",)),
        ("MITDB", "missing_rec", 0, ("MLII", "V5")),
        ("MITDB", "missing_rec", 360.0, ()),
    ],
)
def test_prepare_buffer_rejects_incomplete_or_invalid_metadata(
    ingestion_env,
    dataset_code: str | None,
    record_id: str | None,
    sample_rate_hz: float,
    signals: tuple[str, ...],
):
    """Verify StreamMetadataError when metadata is incomplete/invalid and catalog has no fallback."""
    service: IngestionService = ingestion_env["service"]
    session_factory = ingestion_env["session_factory"]
    metadata_overrides = ingestion_env["metadata_overrides"]

    invalid_patient_id = uuid.uuid4()
    with session_factory() as db:
        db.add(
            Patient(
                patient_id=invalid_patient_id,
                label="Invalid Patient",
                dataset_source="MITDB",
                source_record="100",
                signals=[],
            )
        )
        db.commit()

    metadata_overrides[invalid_patient_id] = SimpleNamespace(
        dataset_code=dataset_code,
        record_id=record_id,
        sample_rate_hz=sample_rate_hz,
        signals=signals,
    )

    with pytest.raises(StreamMetadataError):
        service.prepare_buffer(invalid_patient_id)


# endregion

# region Pub/Sub & Replay Tests


def test_subscribe_verifies_assignment_and_unsubscribe_detaches(ingestion_env):
    """Verify subscribe checks clinician assignment, binds to topic, and unsubscribe closes handle."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]
    clinician_id: uuid.UUID = ingestion_env["clinician_id"]
    broker: PubSubBroker = ingestion_env["broker"]

    with pytest.raises(StreamMetadataError, match="not assigned"):
        service.subscribe(patient_id, clinician_id=uuid.uuid4())

    sub = service.subscribe(patient_id, clinician_id=clinician_id)
    assert sub.topic == f"patient:{patient_id}:signals"
    assert broker.subscriber_count(f"patient:{patient_id}:signals") == 1

    service.unsubscribe(sub)
    assert sub.closed is True
    assert broker.subscriber_count(f"patient:{patient_id}:signals") == 0


def test_step_replay_publishes_window_and_handles_missing_or_exhausted(ingestion_env):
    """Verify step_replay requires a buffer, fans out windows, and returns (None, 0) at end."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]

    with pytest.raises(StreamStateError, match="No stream buffer"):
        service.step_replay(patient_id)

    service.prepare_buffer(patient_id, window_size=4, step=4)
    sub = service.subscribe(patient_id)

    w1, delivered1 = service.step_replay(patient_id)
    assert isinstance(w1, StreamWindow)
    assert delivered1 == 1
    assert sub.poll() == w1

    w2, delivered2 = service.step_replay(patient_id)
    assert isinstance(w2, StreamWindow)
    assert delivered2 == 1
    assert sub.poll() == w2

    w3, delivered3 = service.step_replay(patient_id)
    assert w3 is None
    assert delivered3 == 0


def test_replay_async_emits_windows_and_updates_emitted_count(ingestion_env):
    """Verify replay_async emits up to max_windows and updates emitted_windows."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]
    service.prepare_buffer(patient_id, window_size=2, step=2)

    emitted = asyncio.run(
        service.replay_async(patient_id, interval_seconds=0.0, max_windows=3)
    )
    assert emitted == 3
    status = service.get_replay_status(patient_id)
    assert status.emitted_windows == 3
    assert status.buffer is not None
    assert status.buffer.cursor == 6


def test_buffer_status_returns_snapshot_or_raises_stream_state_error(ingestion_env):
    """Verify buffer_status raises StreamStateError if unprepared and returns snapshot once ready."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]

    with pytest.raises(StreamStateError):
        service.buffer_status(patient_id)

    service.prepare_buffer(patient_id, window_size=4, step=2)
    status = service.buffer_status(patient_id)
    assert isinstance(status, BufferStatus)
    assert status.total_samples == 10
    assert status.cursor == 0


# endregion

# region Background Replay Lifecycle Tests


def test_start_get_status_and_stop_replay_lifecycle(ingestion_env):
    """Verify start_replay launches a task, is idempotent while running, and stop_replay cancels it."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]
    clinician_id: uuid.UUID = ingestion_env["clinician_id"]

    async def test_run_lifecycle() -> tuple[ReplayStatus, ReplayStatus, ReplayStatus]:
        started = await service.start_replay(
            patient_id,
            clinician_id=clinician_id,
            window_size=2,
            step=2,
            interval_seconds=1.0,
            max_windows=5,
        )
        await asyncio.sleep(0.05)
        duplicate = await service.start_replay(
            patient_id,
            clinician_id=clinician_id,
            window_size=2,
            step=2,
            interval_seconds=1.0,
            max_windows=5,
        )
        stopped = await service.stop_replay(patient_id)
        return started, duplicate, stopped

    started, duplicate, stopped = asyncio.run(test_run_lifecycle())

    assert started.patient_id == patient_id
    assert started.running is True
    assert duplicate.running is True
    assert stopped.running is False
    assert stopped.buffer is not None
    assert stopped.emitted_windows >= 1


def test_stop_replay_is_safe_when_no_task_running(ingestion_env):
    """Verify stop_replay returns a non-running ReplayStatus when no background task exists."""
    service: IngestionService = ingestion_env["service"]
    patient_id: uuid.UUID = ingestion_env["patient_id"]

    status = asyncio.run(service.stop_replay(patient_id))

    assert isinstance(status, ReplayStatus)
    assert status.patient_id == patient_id
    assert status.running is False
    assert status.emitted_windows == 0
    assert status.buffer is None


# endregion
