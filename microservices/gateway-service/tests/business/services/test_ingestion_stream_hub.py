"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for IngestionStreamHub fan-out, deduplication, reconnect, and lifecycle.
    Responsibility: Verifies shared per-patient subscription deduplication, bounded queue drop-oldest
    broadcasting, exponential backoff reconnect on IngestionStreamError, unsubscribe task cleanup,
    and hub shutdown semantics.
    Independence: Uses SimpleNamespace/Mock stubs and asyncio.run; no network or FastAPI app required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock
import uuid

# Third party
import pytest

# Business layer
from business.services.ingestion_stream_hub import IngestionStreamHub
from integration.ingestion_stream_client import IngestionStreamError

# endregion

# region Helpers


def fixture_client_stub(stream_factory):
    """Build a minimal IngestionStreamClient stub using SimpleNamespace and Mock."""
    return SimpleNamespace(
        stream_patient_windows=Mock(side_effect=stream_factory),
    )


# endregion

# region Hub Tests


def test_subscribe_deduplicates_upstream_stream_and_broadcasts_to_subscribers():
    """Verify two subscribers for the same patient share one stream and receive payloads."""
    patient_id = uuid.uuid4()
    started = asyncio.Event()
    release_first = asyncio.Event()
    second_received = asyncio.Event()
    stream_calls: list[uuid.UUID] = []

    async def fixture_stream(pid: uuid.UUID):
        stream_calls.append(pid)
        started.set()
        await release_first.wait()
        yield {"type": "window", "patient_id": str(pid), "window": {"seq": 1}}
        await asyncio.sleep(10)

    client = fixture_client_stub(fixture_stream)
    hub = IngestionStreamHub(client=client, queue_maxsize=16, reconnect_delay=0.05)

    async def fixture_run():
        received_a: list[dict[str, object]] = []
        received_b: list[dict[str, object]] = []

        async def fixture_sub_a():
            async with hub.subscribe(patient_id) as queue_a:
                received_a.append(await asyncio.wait_for(queue_a.get(), timeout=2.0))

        async def fixture_sub_b():
            async with hub.subscribe(patient_id) as queue_b:
                received_b.append(await asyncio.wait_for(queue_b.get(), timeout=2.0))
                second_received.set()

        task_a = asyncio.create_task(fixture_sub_a())
        await asyncio.wait_for(started.wait(), timeout=2.0)
        task_b = asyncio.create_task(fixture_sub_b())

        await asyncio.sleep(0.02)
        release_first.set()

        await asyncio.gather(task_a, task_b)
        await asyncio.wait_for(second_received.wait(), timeout=2.0)
        await hub.close()

        assert received_a == [{"type": "window", "patient_id": str(patient_id), "window": {"seq": 1}}]
        assert received_b == [{"type": "window", "patient_id": str(patient_id), "window": {"seq": 1}}]

    asyncio.run(fixture_run())
    assert stream_calls == [patient_id]


def test_broadcast_drops_oldest_when_subscriber_queue_is_full():
    """Verify bounded subscriber queue drops oldest payload instead of blocking."""
    patient_id = uuid.uuid4()
    done = asyncio.Event()

    async def fixture_stream(pid: uuid.UUID):
        for seq in (1, 2, 3):
            yield {"type": "window", "patient_id": str(pid), "window": {"seq": seq}}
        done.set()
        await asyncio.sleep(10)

    client = fixture_client_stub(fixture_stream)
    hub = IngestionStreamHub(client=client, queue_maxsize=2, reconnect_delay=0.05)

    async def fixture_run():
        async with hub.subscribe(patient_id) as queue:
            await asyncio.wait_for(done.wait(), timeout=2.0)
            await asyncio.sleep(0.02)
            assert queue.qsize() == 2
            first = queue.get_nowait()
            second = queue.get_nowait()
            assert [first["window"]["seq"], second["window"]["seq"]] == [2, 3]
        await hub.close()

    asyncio.run(fixture_run())


def test_run_channel_reconnects_with_backoff_after_ingestion_stream_error(
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify IngestionStreamError triggers retry with capped exponential backoff."""
    patient_id = uuid.uuid4()
    attempts = 0
    sleep_calls: list[float] = []
    received_second_attempt = asyncio.Event()
    stop_stream = asyncio.Event()
    real_sleep = asyncio.sleep

    async def fixture_stream(pid: uuid.UUID):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise IngestionStreamError("temporary failure")
        yield {"type": "window", "patient_id": str(pid), "window": {"seq": 99}}
        received_second_attempt.set()
        await stop_stream.wait()

    async def fixture_sleep(delay: float):
        sleep_calls.append(delay)
        await real_sleep(0)

    monkeypatch.setattr(asyncio, "sleep", fixture_sleep)

    client = fixture_client_stub(fixture_stream)
    hub = IngestionStreamHub(client=client, reconnect_delay=2.0)

    async def fixture_run():
        async with hub.subscribe(patient_id) as queue:
            payload = await asyncio.wait_for(queue.get(), timeout=2.0)
            assert payload["window"] == {"seq": 99}
            await asyncio.wait_for(received_second_attempt.wait(), timeout=2.0)
        stop_stream.set()
        await hub.close()

    asyncio.run(fixture_run())

    assert attempts == 2
    assert sleep_calls == [pytest.approx(2.0)]



def test_subscribe_after_close_raises_runtime_error():
    """Verify subscribing to a closed hub raises RuntimeError."""
    client = fixture_client_stub(lambda _pid: None)
    hub = IngestionStreamHub(client=client)

    async def fixture_run():
        await hub.close()
        with pytest.raises(RuntimeError, match="IngestionStreamHub is closed"):
            async with hub.subscribe(uuid.uuid4()):
                pass

    asyncio.run(fixture_run())


def test_unsubscribe_cancels_channel_task_when_last_subscriber_leaves():
    """Verify upstream channel task is cancelled and removed when no subscribers remain."""
    patient_id = uuid.uuid4()
    entered = asyncio.Event()
    cancelled = asyncio.Event()

    async def fixture_stream(pid: uuid.UUID):
        entered.set()
        try:
            await asyncio.sleep(60)
            yield {"patient_id": str(pid)}
        except asyncio.CancelledError:
            cancelled.set()
            raise

    client = fixture_client_stub(fixture_stream)
    hub = IngestionStreamHub(client=client)

    async def fixture_run():
        async with hub.subscribe(patient_id):
            await asyncio.wait_for(entered.wait(), timeout=2.0)
            assert patient_id in hub._channels

        await asyncio.wait_for(cancelled.wait(), timeout=2.0)
        assert patient_id not in hub._channels
        await hub.close()

    asyncio.run(fixture_run())


# endregion
