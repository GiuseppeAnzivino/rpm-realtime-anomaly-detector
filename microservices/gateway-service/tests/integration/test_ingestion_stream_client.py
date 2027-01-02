"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for the async NDJSON IngestionStreamClient.
    Responsibility: Verifies base_url normalization and validation, X-Internal-Key and Accept
    headers, missing/blank API key handling, HTTP 4xx/5xx error responses, NDJSON line parsing
    (skipping blank lines, rejecting invalid JSON or non-dict payloads), httpx transport errors,
    and timeout wiring.
    Independence: Uses httpx.MockTransport and asyncio.run; no live network or FastAPI app required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import asyncio
import json
import uuid

# Third party
import httpx
import pytest

# Integration layer
from integration.ingestion_stream_client import (
    IngestionStreamClient,
    IngestionStreamError,
)

# endregion

# region Helpers


def fixture_collect(async_iterator) -> list[dict[str, object]]:
    """Consume an async iterator to a list using asyncio.run."""

    async def fixture_drain() -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        async for item in async_iterator:
            items.append(item)
        return items

    return asyncio.run(fixture_drain())


def fixture_patch_async_client(
    monkeypatch: pytest.MonkeyPatch,
    handler,
    captured_timeouts: list[httpx.Timeout] | None = None,
) -> None:
    """Replace httpx.AsyncClient with a transport-backed client capturing timeouts."""
    real_async_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)

    class _ClientProxy:
        def __init__(self, timeout=None, **kwargs):
            if captured_timeouts is not None and timeout is not None:
                captured_timeouts.append(timeout)
            kwargs.pop("transport", None)
            self._client = real_async_client(transport=transport, timeout=timeout, **kwargs)

        async def __aenter__(self) -> httpx.AsyncClient:
            return await self._client.__aenter__()

        async def __aexit__(self, exc_type, exc, tb) -> None:
            await self._client.__aexit__(exc_type, exc, tb)

    monkeypatch.setattr(httpx, "AsyncClient", _ClientProxy)



# endregion

# region Client Construction Tests


def test_client_normalizes_base_url():
    """Verify trailing slashes and surrounding whitespace are stripped from base_url."""
    client = IngestionStreamClient(
        base_url="  http://ingestion-service:8000///  ",
        internal_api_key="secret-key",
    )

    assert client.base_url == "http://ingestion-service:8000"


@pytest.mark.parametrize("bad_url", ["", "   ", "///"], ids=["empty", "spaces", "slashes"])
def test_client_rejects_empty_base_url(bad_url: str):
    """Verify ValueError is raised when base_url is empty after normalization."""
    with pytest.raises(ValueError, match="base_url must not be empty"):
        IngestionStreamClient(base_url=bad_url, internal_api_key="secret-key")


# endregion

# region Auth & Transport Tests


@pytest.mark.parametrize("api_key", ["", "   "], ids=["empty", "blank"])
def test_stream_rejects_missing_api_key(api_key: str):
    """Verify missing or blank internal_api_key raises IngestionStreamError before requesting."""
    client = IngestionStreamClient(
        base_url="http://ingestion-service:8000",
        internal_api_key=api_key,
    )

    with pytest.raises(IngestionStreamError, match="INGESTION_INTERNAL_API_KEY is not configured"):
        fixture_collect(client.stream_patient_windows(uuid.uuid4()))


def test_stream_yields_parsed_ndjson_and_sends_headers(monkeypatch: pytest.MonkeyPatch):
    """Verify NDJSON lines are parsed, blank lines skipped, and auth/Accept headers sent."""
    patient_id = uuid.uuid4()
    seen_requests: list[httpx.Request] = []
    captured_timeouts: list[httpx.Timeout] = []

    line_1 = json.dumps({"type": "window", "patient_id": str(patient_id), "window": {"seq": 1}})
    line_2 = json.dumps({"type": "window", "patient_id": str(patient_id), "window": {"seq": 2}})
    body = f"\n  {line_1}\n\n{line_2}\n".encode("utf-8")

    def fixture_handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        return httpx.Response(
            status_code=200,
            headers={"content-type": "application/x-ndjson"},
            content=body,
        )

    fixture_patch_async_client(monkeypatch, fixture_handler, captured_timeouts)

    client = IngestionStreamClient(
        base_url="http://ingestion-service:8000/",
        internal_api_key="  key-123  ",
        connect_timeout=2.5,
        read_timeout=12.0,
    )
    items = fixture_collect(client.stream_patient_windows(patient_id))

    assert items == [
        {"type": "window", "patient_id": str(patient_id), "window": {"seq": 1}},
        {"type": "window", "patient_id": str(patient_id), "window": {"seq": 2}},
    ]
    assert len(seen_requests) == 1
    assert str(seen_requests[0].url) == f"http://ingestion-service:8000/internal/streams/{patient_id}"
    assert seen_requests[0].headers["X-Internal-Key"] == "key-123"
    assert seen_requests[0].headers["Accept"] == "application/x-ndjson"

    assert len(captured_timeouts) == 1
    timeout = captured_timeouts[0]
    assert timeout.connect == pytest.approx(2.5)
    assert timeout.read == pytest.approx(12.0)
    assert timeout.write == pytest.approx(2.5)
    assert timeout.pool == pytest.approx(2.5)


@pytest.mark.parametrize("status_code", [401, 403, 404, 500, 503])
def test_stream_raises_on_http_error_status(monkeypatch: pytest.MonkeyPatch, status_code: int):
    """Verify non-2xx responses raise IngestionStreamError with status and body."""

    def fixture_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=status_code, text="Invalid internal key")

    fixture_patch_async_client(monkeypatch, fixture_handler)

    client = IngestionStreamClient(
        base_url="http://ingestion-service:8000",
        internal_api_key="key-123",
    )

    with pytest.raises(IngestionStreamError, match=f"HTTP {status_code}"):
        fixture_collect(client.stream_patient_windows(uuid.uuid4()))


def test_stream_raises_on_invalid_json_line(monkeypatch: pytest.MonkeyPatch):
    """Verify malformed NDJSON lines raise IngestionStreamError."""

    def fixture_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, text='{"ok": true}\nnot-json\n')

    fixture_patch_async_client(monkeypatch, fixture_handler)

    client = IngestionStreamClient(
        base_url="http://ingestion-service:8000",
        internal_api_key="key-123",
    )

    with pytest.raises(IngestionStreamError, match="Invalid NDJSON payload"):
        fixture_collect(client.stream_patient_windows(uuid.uuid4()))


@pytest.mark.parametrize("raw_payload", ["[1, 2, 3]", '"hello"', "42", "null"])
def test_stream_raises_on_non_object_json_payload(
    monkeypatch: pytest.MonkeyPatch,
    raw_payload: str,
):
    """Verify JSON values other than objects raise IngestionStreamError."""

    def fixture_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, text=f"{raw_payload}\n")

    fixture_patch_async_client(monkeypatch, fixture_handler)

    client = IngestionStreamClient(
        base_url="http://ingestion-service:8000",
        internal_api_key="key-123",
    )

    with pytest.raises(IngestionStreamError, match="Expected JSON object"):
        fixture_collect(client.stream_patient_windows(uuid.uuid4()))


def test_stream_wraps_httpx_transport_errors(monkeypatch: pytest.MonkeyPatch):
    """Verify httpx.HTTPError is wrapped in IngestionStreamError."""
    patient_id = uuid.uuid4()

    def fixture_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    fixture_patch_async_client(monkeypatch, fixture_handler)

    client = IngestionStreamClient(
        base_url="http://ingestion-service:8000",
        internal_api_key="key-123",
    )

    with pytest.raises(IngestionStreamError, match=str(patient_id)):
        fixture_collect(client.stream_patient_windows(patient_id))


# endregion
