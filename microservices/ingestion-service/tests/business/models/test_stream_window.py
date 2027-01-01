"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for StreamWindow and BufferStatus business models.
    Responsibility: Verifies default values, metadata/array retention, equality semantics,
    and immutability of sliding-window replay snapshots.
    Independence: Pure unit tests using in-memory NumPy arrays; no I/O or fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import FrozenInstanceError

# Third party
import numpy as np
import pytest

# Business models
from business.models.stream_window import BufferStatus, StreamWindow

# endregion

# region StreamWindow Tests


def test_stream_window_creates_instance_and_defaults_is_final():
    """Verify StreamWindow stores fields, preserves dtype/shape, and defaults is_final to False."""
    signals = np.array([[0.1, 0.2], [0.3, 0.4]], dtype=np.float32)

    window = StreamWindow(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        start_sample=0,
        end_sample=2,
        signals=signals,
    )

    assert window.record_id == "100"
    assert window.pn_dir == "mitdb"
    assert window.sample_rate_hz == 360.0
    assert window.channel_names == ("MLII", "V5")
    assert window.start_sample == 0
    assert window.end_sample == 2
    assert window.signals.shape == (2, 2)
    assert window.signals.dtype == np.float32
    assert window.is_final is False


def test_stream_window_supports_is_final_and_is_frozen():
    """Verify StreamWindow honors explicit is_final and rejects attribute mutation."""
    signals = np.zeros((4, 1), dtype=np.float32)
    window = StreamWindow(
        record_id="101",
        pn_dir="mitdb",
        sample_rate_hz=250.0,
        channel_names=("MLII",),
        start_sample=996,
        end_sample=1000,
        signals=signals,
        is_final=True,
    )

    assert window.is_final is True

    with pytest.raises(FrozenInstanceError):
        window.is_final = False  # type: ignore[misc]


def test_stream_window_metadata_and_array_reference():
    """Verify two StreamWindow instances sharing the same array keep matching metadata and values."""
    signals = np.ones((2, 1), dtype=np.float32)
    w1 = StreamWindow("100", "mitdb", 360.0, ("MLII",), 0, 2, signals)
    w2 = StreamWindow("100", "mitdb", 360.0, ("MLII",), 0, 2, signals)

    assert (
        w1.record_id,
        w1.pn_dir,
        w1.sample_rate_hz,
        w1.channel_names,
        w1.start_sample,
        w1.end_sample,
        w1.is_final,
    ) == (
        w2.record_id,
        w2.pn_dir,
        w2.sample_rate_hz,
        w2.channel_names,
        w2.start_sample,
        w2.end_sample,
        w2.is_final,
    )
    assert np.array_equal(w1.signals, w2.signals)
    assert w1.signals is w2.signals



# endregion

# region BufferStatus Tests


def test_buffer_status_creates_instance_and_is_frozen():
    """Verify BufferStatus stores cursor metrics and rejects attribute mutation."""
    status = BufferStatus(
        record_id="100",
        pn_dir="mitdb",
        total_samples=650000,
        cursor=720,
        window_size=360,
        step=180,
        exhausted=False,
    )

    assert status.record_id == "100"
    assert status.pn_dir == "mitdb"
    assert status.total_samples == 650000
    assert status.cursor == 720
    assert status.window_size == 360
    assert status.step == 180
    assert status.exhausted is False

    with pytest.raises(FrozenInstanceError):
        status.exhausted = True  # type: ignore[misc]


def test_buffer_status_equality():
    """Verify BufferStatus uses value-based dataclass equality."""
    s1 = BufferStatus("100", "mitdb", 1000, 1000, 250, 125, True)
    s2 = BufferStatus("100", "mitdb", 1000, 1000, 250, 125, True)

    assert s1 == s2


# endregion
