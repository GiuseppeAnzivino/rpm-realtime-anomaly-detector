"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for internal NDJSON streaming API routes.
    Responsibility: Verifies INTERNAL_API_KEY authentication via environment variables (missing,
    invalid, unset, valid), NDJSON streaming output for StreamWindow, Pydantic model_dump, and
    plain window payloads, empty-poll sleep loop, client disconnect and closed-subscription
    termination, UUID validation, and guaranteed unsubscribe on errors without hanging TestClient.
    Independence: Uses FastAPI TestClient, direct async endpoint checks, monkeypatch on
    os.environ, and dependency_overrides on get_ingestion_service.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest

from api.dependencies import get_ingestion_service
from api.routes.internal import router, stream_patient_windows
from business.models import StreamWindow

# endregion

# region Helpers


def fixture_build_app(service: SimpleNamespace) -> FastAPI:
    """Build a minimal FastAPI app with the internal router and service override."""
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_ingestion_service] = lambda: service
    return app


def fixture_service_stub(
    side_effects: list[object],
    *,
    close_on_exhausted: bool = False,
):
    """Build a minimal service and subscription stub using SimpleNamespace and Mock."""
    queued = list(side_effects)
    polls = 0
    subscription = SimpleNamespace(closed=False)

    def fixture_poll():
        nonlocal polls
        polls += 1
        if not queued:
            if close_on_exhausted:
                subscription.closed = True
            return None
        item = queued.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    subscription.poll = Mock(side_effect=fixture_poll)
    service = SimpleNamespace(
        subscription=subscription,
        polls=lambda: polls,
        subscribe=Mock(return_value=subscription),
        unsubscribe=Mock(),
    )
    return service, subscription


# endregion

# region Auth Tests


@pytest.mark.parametrize(
    ("expected_key", "sent_key"),
    [
        ("secret-internal-key", None),
        ("secret-internal-key", "wrong-key"),
        ("secret-internal-key", "secret-internal-key-extra"),
        ("", "anything"),
        (None, "anything"),
    ],
)
def test_stream_rejects_missing_or_invalid_internal_key(
    monkeypatch: pytest.MonkeyPatch,
    expected_key: str | None,
    sent_key: str | None,
):
    """Verify 401 when X-Internal-Key is missing, mismatched, or INTERNAL_API_KEY is unset."""
    if expected_key is None:
        monkeypatch.delenv("INTERNAL_API_KEY", raising=False)
    else:
        monkeypatch.setenv("INTERNAL_API_KEY", expected_key)

    service, _sub = fixture_service_stub([])
    app = fixture_build_app(service)
    headers = {"X-Internal-Key": sent_key} if sent_key is not None else {}

    with TestClient(app) as client:
        resp = client.get(f"/internal/streams/{uuid.uuid4()}", headers=headers)

    assert resp.status_code == 401
    assert resp.json() == {"detail": "Invalid internal key"}
    service.subscribe.assert_not_called()
    service.unsubscribe.assert_not_called()


def test_stream_rejects_invalid_patient_uuid(monkeypatch: pytest.MonkeyPatch):
    """Verify malformed UUID path parameter returns 422."""
    monkeypatch.setenv("INTERNAL_API_KEY", "secret-internal-key")
    service, _sub = fixture_service_stub([])
    app = fixture_build_app(service)

    with TestClient(app) as client:
        resp = client.get(
            "/internal/streams/not-a-uuid",
            headers={"X-Internal-Key": "secret-internal-key"},
        )

    assert resp.status_code == 422


# endregion

# region Streaming Tests


def test_stream_emits_ndjson_windows_polls_empty_and_unsubscribes(
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify NDJSON formatting, StreamWindow/model_dump handling, sleep on None, and unsubscribe."""
    monkeypatch.setenv("INTERNAL_API_KEY", "secret-internal-key")
    patient_id = uuid.uuid4()

    sleep_calls: list[float] = []

    async def fixture_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    monkeypatch.setattr(asyncio, "sleep", fixture_sleep)

    stream_window = StreamWindow(
        record_id="rec-1",
        pn_dir="patient_1/rec-1",
        sample_rate_hz=250.0,
        channel_names=("ECG",),
        start_sample=0,
        end_sample=2,
        signals=SimpleNamespace(tolist=lambda: [[1.0, 2.0]]),
        is_final=False,
    )
    pydantic_window = SimpleNamespace(
        model_dump=Mock(return_value={"start_sample": 2, "end_sample": 4})
    )
    service, sub = fixture_service_stub(
        [
            None,
            stream_window,
            pydantic_window,
            {"start_sample": 4, "end_sample": 6},
        ],
        close_on_exhausted=True,
    )

    disconnect_checks = 0

    async def fixture_is_disconnected() -> bool:
        nonlocal disconnect_checks
        disconnect_checks += 1
        return False

    request = SimpleNamespace(is_disconnected=fixture_is_disconnected)

    async def fixture_run():
        response = await stream_patient_windows(
            patient_id=patient_id,
            request=request,  # type: ignore[arg-type]
            service=service,  # type: ignore[arg-type]
            x_internal_key="secret-internal-key",
        )
        assert response.media_type == "application/x-ndjson"
        return [chunk async for chunk in response.body_iterator]

    chunks = asyncio.run(fixture_run())

    parsed = [json.loads(line) for chunk in chunks for line in chunk.splitlines() if line]
    assert parsed == [
        {
            "type": "window",
            "patient_id": str(patient_id),
            "window": {
                "record_id": "rec-1",
                "pn_dir": "patient_1/rec-1",
                "sample_rate_hz": 250.0,
                "channel_names": ["ECG"],
                "start_sample": 0,
                "end_sample": 2,
                "signals": [[1.0, 2.0]],
                "is_final": False,
            },
        },
        {
            "type": "window",
            "patient_id": str(patient_id),
            "window": {"start_sample": 2, "end_sample": 4},
        },
        {
            "type": "window",
            "patient_id": str(patient_id),
            "window": {"start_sample": 4, "end_sample": 6},
        },
    ]
    pydantic_window.model_dump.assert_called_once_with(mode="json")
    service.subscribe.assert_called_once_with(patient_id)
    service.unsubscribe.assert_called_once_with(sub)
    assert len(sleep_calls) == 2
    assert all(delay == pytest.approx(0.25) for delay in sleep_calls)


def test_stream_stops_on_client_disconnect(monkeypatch: pytest.MonkeyPatch):
    """Verify generator exits immediately and unsubscribes when client disconnects."""
    monkeypatch.setenv("INTERNAL_API_KEY", "secret-internal-key")
    patient_id = uuid.uuid4()
    service, sub = fixture_service_stub([{"start_sample": 0, "end_sample": 2}])

    async def fixture_is_disconnected() -> bool:
        return True

    request = SimpleNamespace(is_disconnected=fixture_is_disconnected)

    async def fixture_run():
        response = await stream_patient_windows(
            patient_id=patient_id,
            request=request,  # type: ignore[arg-type]
            service=service,  # type: ignore[arg-type]
            x_internal_key="secret-internal-key",
        )
        return [chunk async for chunk in response.body_iterator]

    assert asyncio.run(fixture_run()) == []
    sub.poll.assert_not_called()
    service.subscribe.assert_called_once_with(patient_id)
    service.unsubscribe.assert_called_once_with(sub)


def test_stream_unsubscribes_on_unexpected_error(monkeypatch: pytest.MonkeyPatch):
    """Verify subscription is unsubscribed when an unexpected error occurs in the stream."""
    monkeypatch.setenv("INTERNAL_API_KEY", "secret-internal-key")
    patient_id = uuid.uuid4()
    service, sub = fixture_service_stub([RuntimeError("boom")])

    async def fixture_is_disconnected() -> bool:
        return False

    request = SimpleNamespace(is_disconnected=fixture_is_disconnected)

    async def fixture_run():
        response = await stream_patient_windows(
            patient_id=patient_id,
            request=request,  # type: ignore[arg-type]
            service=service,  # type: ignore[arg-type]
            x_internal_key="secret-internal-key",
        )
        with pytest.raises(RuntimeError, match="boom"):
            async for _ in response.body_iterator:
                pass

    asyncio.run(fixture_run())

    service.subscribe.assert_called_once_with(patient_id)
    service.unsubscribe.assert_called_once_with(sub)


def test_stream_direct_auth_failure(monkeypatch: pytest.MonkeyPatch):
    """Verify direct endpoint call raises 401 on invalid key before subscribing."""
    monkeypatch.setenv("INTERNAL_API_KEY", "secret-internal-key")
    service, _sub = fixture_service_stub([])
    request = SimpleNamespace(is_disconnected=Mock())

    async def fixture_run():
        with pytest.raises(HTTPException) as exc_info:
            await stream_patient_windows(
                patient_id=uuid.uuid4(),
                request=request,  # type: ignore[arg-type]
                service=service,  # type: ignore[arg-type]
                x_internal_key="wrong",
            )
        assert exc_info.value.status_code == 401

    asyncio.run(fixture_run())
    service.subscribe.assert_not_called()


# endregion
