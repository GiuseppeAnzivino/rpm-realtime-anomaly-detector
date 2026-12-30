"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for StreamBuffer sliding-window replay semantics.
    Responsibility: Verifies constructor validation, 2D signal append/casting,
    step-based cursor advancement, peek/next window boundaries, partial tail handling,
    reset modes, and status snapshots.
    Independence: Pure in-memory NumPy tests; no external services or conftest fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
import numpy as np
import pytest

# Business models
from business.models.stream_window import BufferStatus

# Business streaming
from business.streaming import StreamBuffer

# endregion

# region Fixtures


@pytest.fixture(name="buffer")
def fixture_buffer() -> StreamBuffer:
    """Provide a StreamBuffer with window_size=4, step=2, and 2 channels."""
    return StreamBuffer(
        record_id=" 100 ",
        pn_dir=" mitdb ",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        window_size=4,
        step=2,
    )


# endregion

# region Initialization & Append Tests


@pytest.mark.parametrize(
    ("record_id", "pn_dir", "fs", "channels", "window_size", "step"),
    [
        ("", "mitdb", 360.0, ("MLII",), 4, 2),
        ("   ", "mitdb", 360.0, ("MLII",), 4, 2),
        ("100", "", 360.0, ("MLII",), 4, 2),
        ("100", "   ", 360.0, ("MLII",), 4, 2),
        ("100", "mitdb", 0.0, ("MLII",), 4, 2),
        ("100", "mitdb", -10.0, ("MLII",), 4, 2),
        ("100", "mitdb", 360.0, (), 4, 2),
        ("100", "mitdb", 360.0, ("MLII",), 0, 2),
        ("100", "mitdb", 360.0, ("MLII",), 4, 0),
    ],
)
def test_init_rejects_invalid_parameters(
    record_id: str,
    pn_dir: str,
    fs: float,
    channels: tuple[str, ...],
    window_size: int,
    step: int,
):
    """Verify StreamBuffer rejects blank identifiers, non-positive rates/sizes, and empty channels."""
    with pytest.raises(ValueError):
        StreamBuffer(
            record_id=record_id,
            pn_dir=pn_dir,
            sample_rate_hz=fs,
            channel_names=channels,
            window_size=window_size,
            step=step,
        )


def test_append_casts_float32_concatenates_and_handles_empty(buffer: StreamBuffer):
    """Verify append casts to float32, ignores empty chunks, and concatenates along axis 0."""
    assert buffer.append(np.empty((0, 2), dtype=np.float64)) == 0

    first = np.array([[1, 2], [3, 4]], dtype=np.float64)
    second = np.array([[5, 6], [7, 8]], dtype=np.int16)

    assert buffer.append(first) == 2
    assert buffer.append(second) == 4
    assert buffer._signals.dtype == np.float32  # pylint: disable=protected-access
    assert np.array_equal(
        buffer._signals,  # pylint: disable=protected-access
        np.array([[1, 2], [3, 4], [5, 6], [7, 8]], dtype=np.float32),
    )


@pytest.mark.parametrize(
    "bad_array",
    [
        np.array([1.0, 2.0, 3.0], dtype=np.float32),
        np.ones((2, 3), dtype=np.float32),
        np.ones((2, 1), dtype=np.float32),
    ],
)
def test_append_rejects_wrong_ndim_or_channel_count(buffer: StreamBuffer, bad_array: np.ndarray):
    """Verify append raises ValueError for non-2D arrays or mismatched channel counts."""
    with pytest.raises(ValueError):
        buffer.append(bad_array)


# endregion

# region Step & Window Replay Tests


def test_next_window_advances_cursor_by_step_when_equal_to_window_size():
    """Verify contiguous non-overlapping windows when step equals window_size."""
    buf = StreamBuffer(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        window_size=4,
        step=4,
    )
    samples = np.arange(16, dtype=np.float32).reshape(8, 2)
    buf.append(samples)

    w1 = buf.next_window()
    assert w1 is not None
    assert (w1.start_sample, w1.end_sample, w1.is_final) == (0, 4, False)
    assert buf.status().cursor == 4

    w2 = buf.next_window()
    assert w2 is not None
    assert (w2.start_sample, w2.end_sample, w2.is_final) == (4, 8, True)
    assert buf.status().cursor == 8
    assert buf.next_window() is None


def test_next_window_advances_cursor_by_step_greater_than_window_size():
    """Verify cursor jumps by step even when step skips samples between windows."""
    buf = StreamBuffer(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        window_size=3,
        step=5,
    )
    samples = np.arange(24, dtype=np.float32).reshape(12, 2)
    buf.append(samples)

    w1 = buf.next_window()
    assert w1 is not None
    assert (w1.start_sample, w1.end_sample, w1.is_final) == (0, 3, False)
    assert buf.status().cursor == 5

    w2 = buf.next_window()
    assert w2 is not None
    assert (w2.start_sample, w2.end_sample, w2.is_final) == (5, 8, False)
    assert buf.status().cursor == 10

    # Remaining samples [10:12] have length 2 (< window_size=3), so no window is emitted.
    assert buf.peek_window() is None
    assert buf.next_window() is None
    assert buf.status().cursor == 10


def test_peek_and_next_window_advance_cursor_and_mark_final(buffer: StreamBuffer):
    """Verify peek_window does not advance cursor and next_window marks the exact final window."""
    samples = np.arange(12, dtype=np.float32).reshape(6, 2)
    buffer.append(samples)

    peeked = buffer.peek_window()
    assert peeked is not None
    assert peeked.record_id == "100"
    assert peeked.pn_dir == "mitdb"
    assert peeked.start_sample == 0
    assert peeked.end_sample == 4
    assert peeked.is_final is False
    assert buffer.status().cursor == 0

    w1 = buffer.next_window()
    assert w1 is not None
    assert (w1.start_sample, w1.end_sample, w1.is_final) == (0, 4, False)
    assert np.array_equal(w1.signals, samples[0:4])

    w2 = buffer.next_window()
    assert w2 is not None
    assert (w2.start_sample, w2.end_sample, w2.is_final) == (2, 6, True)
    assert np.array_equal(w2.signals, samples[2:6])

    assert buffer.next_window() is None


def test_partial_tail_disabled_vs_enabled():
    """Verify trailing incomplete window is skipped when disabled and emitted when enabled."""
    samples = np.arange(10, dtype=np.float32).reshape(5, 2)

    strict_buf = StreamBuffer(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        window_size=4,
        step=4,
        allow_partial_tail=False,
    )
    strict_buf.append(samples)
    first_strict = strict_buf.next_window()
    assert first_strict is not None
    assert first_strict.is_final is False
    assert strict_buf.next_window() is None

    tail_buf = StreamBuffer(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        window_size=4,
        step=4,
        allow_partial_tail=True,
    )
    tail_buf.append(samples)
    first_tail = tail_buf.next_window()
    assert first_tail is not None
    assert (first_tail.start_sample, first_tail.end_sample, first_tail.is_final) == (0, 4, False)

    tail = tail_buf.next_window()
    assert tail is not None
    assert (tail.start_sample, tail.end_sample, tail.is_final) == (4, 5, True)
    assert tail.signals.shape == (1, 2)
    assert tail_buf.next_window() is None


# endregion

# region Reset & Status Tests


def test_reset_cursor_and_clear_signals(buffer: StreamBuffer):
    """Verify reset rewinds cursor by default and optionally clears stored samples."""
    buffer.append(np.ones((6, 2), dtype=np.float32))
    buffer.next_window()
    buffer.next_window()
    assert buffer.status().exhausted is True

    buffer.reset()
    status_after_rewind = buffer.status()
    assert status_after_rewind.cursor == 0
    assert status_after_rewind.total_samples == 6
    assert status_after_rewind.exhausted is False

    buffer.reset(clear_signals=True)
    status_after_clear = buffer.status()
    assert status_after_clear.cursor == 0
    assert status_after_clear.total_samples == 0
    assert status_after_clear.exhausted is True


def test_status_returns_buffer_status_snapshot(buffer: StreamBuffer):
    """Verify status() reports accurate cursor, window metrics, and exhaustion flag."""
    initial = buffer.status()
    assert isinstance(initial, BufferStatus)
    assert initial == BufferStatus(
        record_id="100",
        pn_dir="mitdb",
        total_samples=0,
        cursor=0,
        window_size=4,
        step=2,
        exhausted=True,
    )


# endregion
