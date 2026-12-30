"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for PhysioNetStreamer.
    Responsibility: Verifies constructor validation, input bounds, retry/backoff behavior,
    signal normalization, channel selection, and WFDB error mapping.
    Independence: Mocks wfdb.rdsamp and time.sleep via monkeypatch; no network or DB required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import time

# Third party
import numpy as np
import pytest
import wfdb

# Integration layer
from integration.models.stream_payload import FetchedSignalPayload
from integration import PhysioNetStreamer

# Application exceptions
from exceptions import (
    DatasetRecordNotFoundError,
    InvalidSignalSelectionError,
    UpstreamFetchError,
    UpstreamRateLimitError,
)

# endregion

# region Fixtures


@pytest.fixture(name="streamer")
def fixture_streamer() -> PhysioNetStreamer:
    """Provide a PhysioNetStreamer configured without retries for deterministic unit tests."""
    return PhysioNetStreamer(max_retries=0, retry_base_delay_s=0.0)


# endregion

# region Constructor & Validation Tests


@pytest.mark.parametrize("invalid_retries", [-1, -3])
def test_init_rejects_negative_max_retries(invalid_retries: int):
    """Verify PhysioNetStreamer rejects negative max_retries."""
    with pytest.raises(ValueError, match="max_retries must be >= 0"):
        PhysioNetStreamer(max_retries=invalid_retries)


def test_init_rejects_negative_retry_base_delay():
    """Verify PhysioNetStreamer rejects negative retry_base_delay_s."""
    with pytest.raises(ValueError, match="retry_base_delay_s must be >= 0"):
        PhysioNetStreamer(retry_base_delay_s=-0.1)


@pytest.mark.parametrize(
    ("record_id", "pn_dir", "sampfrom", "sampto", "match"),
    [
        ("", "mitdb", 0, None, "record_id must be a non-empty string"),
        ("   ", "mitdb", 0, None, "record_id must be a non-empty string"),
        ("100", "", 0, None, "pn_dir must be a non-empty string"),
        ("100", "   ", 0, None, "pn_dir must be a non-empty string"),
        ("100", "mitdb", -1, None, "sampfrom must be >= 0"),
        ("100", "mitdb", 100, 100, "sampto must be greater than sampfrom"),
        ("100", "mitdb", 200, 100, "sampto must be greater than sampfrom"),
    ],
)
def test_fetch_signals_rejects_invalid_identifiers_and_bounds(
    streamer: PhysioNetStreamer,
    record_id: str,
    pn_dir: str,
    sampfrom: int,
    sampto: int | None,
    match: str,
):
    """Verify fetch_signals validates record identifiers and sample slice bounds."""
    with pytest.raises(ValueError, match=match):
        streamer.fetch_signals(
            record_id,
            pn_dir,
            sampfrom=sampfrom,
            sampto=sampto,
        )


# endregion

# region Retry Tests


def test_call_with_retry_retries_transient_errors_and_succeeds(monkeypatch):
    """Verify _call_with_retry retries retryable errors with backoff before succeeding."""
    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", lambda delay: sleeps.append(delay))

    attempts = {"count": 0}

    def flaky_call():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("HTTP 503 Service Unavailable")
        return "ok"

    client = PhysioNetStreamer(max_retries=2, retry_base_delay_s=0.1)
    result = client._call_with_retry(flaky_call)

    assert result == "ok"
    assert attempts["count"] == 3
    assert len(sleeps) == 2
    assert sleeps[0] >= 0.1
    assert sleeps[1] >= 0.2


def test_call_with_retry_does_not_retry_non_retryable_error(monkeypatch):
    """Verify _call_with_retry immediately re-raises non-retryable exceptions."""
    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", lambda delay: sleeps.append(delay))

    attempts = {"count": 0}

    def bad_signal():
        attempts["count"] += 1
        raise ValueError("malformed signal header")

    client = PhysioNetStreamer(max_retries=3, retry_base_delay_s=0.1)
    with pytest.raises(ValueError, match="malformed signal header"):
        client._call_with_retry(bad_signal)

    assert attempts["count"] == 1
    assert sleeps == []


def test_call_with_retry_exhausts_retries_on_persistent_os_error(monkeypatch):
    """Verify _call_with_retry re-raises OSError after max_retries attempts."""
    monkeypatch.setattr(time, "sleep", lambda _delay: None)

    attempts = {"count": 0}

    def always_fails():
        attempts["count"] += 1
        raise OSError("connection reset")

    client = PhysioNetStreamer(max_retries=2, retry_base_delay_s=0.0)
    with pytest.raises(OSError, match="connection reset"):
        client._call_with_retry(always_fails)

    assert attempts["count"] == 3


# endregion

# region Fetch & Channel Selection Tests


def test_fetch_signals_returns_payload_and_normalizes_1d_signals(
    monkeypatch,
    streamer: PhysioNetStreamer,
):
    """Verify fetch_signals converts 1D arrays to (N, 1) float32 and normalizes channel names."""
    captured: dict[str, object] = {}

    def fake_rdsamp(record: str, *, pn_dir: str, sampfrom: int, sampto: int | None):
        captured.update(record=record, pn_dir=pn_dir, sampfrom=sampfrom, sampto=sampto)
        return (
            np.array([1.0, 2.0, 3.0], dtype=np.float64),
            {"sig_name": [" MLII, "], "fs": 360},
        )

    monkeypatch.setattr(wfdb, "rdsamp", fake_rdsamp)

    payload = streamer.fetch_signals(" 100 ", " mitdb ", sampfrom=10, sampto=13)

    assert isinstance(payload, FetchedSignalPayload)
    assert payload.record_id == "100"
    assert payload.pn_dir == "mitdb"
    assert payload.sample_rate_hz == 360.0
    assert payload.channel_names == ("MLII",)
    assert payload.signals.shape == (3, 1)
    assert payload.signals.dtype == np.float32
    assert np.allclose(payload.signals[:, 0], [1.0, 2.0, 3.0])
    assert captured == {"record": "100", "pn_dir": "mitdb", "sampfrom": 10, "sampto": 13}


def test_fetch_signals_selects_and_reorders_channels_case_insensitively(
    monkeypatch,
    streamer: PhysioNetStreamer,
):
    """Verify fetch_signals slices and reorders columns to match requested channels."""
    def fake_rdsamp(_record: str, *, pn_dir: str, sampfrom: int, sampto: int | None):
        signals = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
        return signals, {"sig_name": ["MLII", "V5"], "fs": 250.0}

    monkeypatch.setattr(wfdb, "rdsamp", fake_rdsamp)

    payload = streamer.fetch_signals("100", "mitdb", channels=(" v5 ", "mlii"))

    assert payload.channel_names == ("V5", "MLII")
    assert payload.signals.shape == (2, 2)
    assert np.array_equal(payload.signals, np.array([[2.0, 1.0], [4.0, 3.0]], dtype=np.float32))


def test_fetch_signals_raises_invalid_signal_selection(
    monkeypatch,
    streamer: PhysioNetStreamer,
):
    """Verify fetch_signals raises InvalidSignalSelectionError for unknown channel names."""
    def fake_rdsamp(_record: str, *, pn_dir: str, sampfrom: int, sampto: int | None):
        return np.ones((4, 1), dtype=np.float32), {"sig_name": ["MLII"], "fs": 360.0}

    monkeypatch.setattr(wfdb, "rdsamp", fake_rdsamp)

    with pytest.raises(InvalidSignalSelectionError, match="V1"):
        streamer.fetch_signals("100", "mitdb", channels=("V1",))


@pytest.mark.parametrize(
    ("raw_error", "expected_exc"),
    [
        (RuntimeError("HTTP 429 Too Many Requests"), UpstreamRateLimitError),
        (RuntimeError("rate limit exceeded"), UpstreamRateLimitError),
        (RuntimeError("404 Not Found"), DatasetRecordNotFoundError),
        (OSError("record not found"), DatasetRecordNotFoundError),
        (OSError("disk read failure"), UpstreamFetchError),
        (ValueError("corrupt dat file"), UpstreamFetchError),
    ],
)
def test_fetch_signals_maps_wfdb_errors_to_domain_exceptions(
    monkeypatch,
    streamer: PhysioNetStreamer,
    raw_error: Exception,
    expected_exc: type[Exception],
):
    """Verify fetch_signals maps WFDB errors to application exceptions and preserves __cause__."""
    def fake_rdsamp(_record: str, *, pn_dir: str, sampfrom: int, sampto: int | None):
        raise raw_error

    monkeypatch.setattr(wfdb, "rdsamp", fake_rdsamp)

    with pytest.raises(expected_exc) as exc_info:
        streamer.fetch_signals("100", "mitdb")

    assert exc_info.value.__cause__ is raw_error


# endregion
