"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for FetchedSignalPayload.
    Responsibility: Verifies field invariants, array dimensionality checks, channel-count
    alignment, and immutability of stream signal payloads.
    Independence: Pure unit tests using in-memory NumPy arrays; no I/O or fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import FrozenInstanceError

# Third party
import numpy as np
import pytest

# Integration models
from integration.models import FetchedSignalPayload

# endregion

# region Tests


def test_fetched_signal_payload_creates_valid_instance():
    """Verify FetchedSignalPayload stores valid metadata, 2D signals, and stays frozen."""
    signals = np.zeros((100, 2), dtype=np.float32)

    payload = FetchedSignalPayload(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        signals=signals,
    )

    assert payload.record_id == "100"
    assert payload.pn_dir == "mitdb"
    assert payload.sample_rate_hz == 360.0
    assert payload.channel_names == ("MLII", "V5")
    assert payload.signals.shape == (100, 2)
    assert payload.signals.dtype == np.float32

    with pytest.raises(FrozenInstanceError):
        payload.record_id = "101"  # type: ignore[misc]


@pytest.mark.parametrize("record_id", ["", "   ", "\t"])
def test_fetched_signal_payload_rejects_blank_record_id(record_id: str):
    """Verify blank or whitespace-only record_id raises ValueError."""
    signals = np.ones((10, 1), dtype=np.float32)

    with pytest.raises(ValueError, match="record_id must be a non-empty string"):
        FetchedSignalPayload(
            record_id=record_id,
            pn_dir="mitdb",
            sample_rate_hz=360.0,
            channel_names=("MLII",),
            signals=signals,
        )


@pytest.mark.parametrize("pn_dir", ["", "   ", "\n"])
def test_fetched_signal_payload_rejects_blank_pn_dir(pn_dir: str):
    """Verify blank or whitespace-only pn_dir raises ValueError."""
    signals = np.ones((10, 1), dtype=np.float32)

    with pytest.raises(ValueError, match="pn_dir must be a non-empty string"):
        FetchedSignalPayload(
            record_id="100",
            pn_dir=pn_dir,
            sample_rate_hz=360.0,
            channel_names=("MLII",),
            signals=signals,
        )


@pytest.mark.parametrize("sample_rate_hz", [0.0, -1.0, -360.0])
def test_fetched_signal_payload_rejects_non_positive_sample_rate(sample_rate_hz: float):
    """Verify non-positive sample_rate_hz raises ValueError."""
    signals = np.ones((10, 1), dtype=np.float32)

    with pytest.raises(ValueError, match="sample_rate_hz must be > 0"):
        FetchedSignalPayload(
            record_id="100",
            pn_dir="mitdb",
            sample_rate_hz=sample_rate_hz,
            channel_names=("MLII",),
            signals=signals,
        )


@pytest.mark.parametrize(
    "signals",
    [
        np.ones((10,), dtype=np.float32),
        np.ones((10, 2, 1), dtype=np.float32),
    ],
)
def test_fetched_signal_payload_rejects_non_2d_signals(signals: np.ndarray):
    """Verify arrays that are not 2D raise ValueError."""
    with pytest.raises(ValueError, match="signals must be a 2D array"):
        FetchedSignalPayload(
            record_id="100",
            pn_dir="mitdb",
            sample_rate_hz=360.0,
            channel_names=("MLII", "V5"),
            signals=signals,
        )


@pytest.mark.parametrize(
    "channel_names",
    [
        (),
        ("MLII",),
        ("MLII", "V5", "V1"),
    ],
)
def test_fetched_signal_payload_rejects_mismatched_channel_names(
    channel_names: tuple[str, ...],
):
    """Verify channel_names length mismatch against signals columns raises ValueError."""
    signals = np.ones((10, 2), dtype=np.float32)

    with pytest.raises(
        ValueError,
        match="channel_names length must match signals channel count",
    ):
        FetchedSignalPayload(
            record_id="100",
            pn_dir="mitdb",
            sample_rate_hz=360.0,
            channel_names=channel_names,
            signals=signals,
        )


# endregion
