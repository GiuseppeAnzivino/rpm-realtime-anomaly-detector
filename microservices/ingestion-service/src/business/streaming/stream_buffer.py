"""BUSINESS STREAMING (STREAM BUFFER)
    Description: In-memory sliding window buffer for physiological signal replay.
    Responsibility: Stores float32 signal samples and advances a cursor across configurable windows.
    Independence: Depends on numpy and business streaming snapshot models.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
import numpy as np

# Business models
from business.models.stream_window import BufferStatus, StreamWindow

# endregion

# region Buffer


class StreamBuffer:
    """Sliding-window in-memory buffer for replayable multi-channel signals."""

    def __init__(
        self,
        *,
        record_id: str,
        pn_dir: str,
        sample_rate_hz: float,
        channel_names: tuple[str, ...],
        window_size: int,
        step: int,
        allow_partial_tail: bool = False,
    ) -> None:
        """Initialize the sliding window buffer.

        Args:
            record_id: Identifier of the replayed PhysioNet record.
            pn_dir: PhysioNet directory/dataset path.
            sample_rate_hz: Sampling rate in Hertz.
            channel_names: Ordered channel names matching the signal columns.
            window_size: Number of samples per emitted window.
            step: Sample advance between consecutive windows.
            allow_partial_tail: If True, emits a shorter trailing window when fewer than
                `window_size` samples remain at the end of the buffer.

        Raises:
            ValueError: If identifiers, sampling rate, channels, window_size, or step are invalid.
        """
        normalized_record = record_id.strip()
        normalized_dir = pn_dir.strip()
        if not normalized_record:
            raise ValueError("record_id must be a non-empty string")
        if not normalized_dir:
            raise ValueError("pn_dir must be a non-empty string")
        if sample_rate_hz <= 0:
            raise ValueError("sample_rate_hz must be > 0")
        if not channel_names:
            raise ValueError("channel_names must not be empty")
        if window_size < 1:
            raise ValueError("window_size must be >= 1")
        if step < 1:
            raise ValueError("step must be >= 1")

        self._record_id = normalized_record
        self._pn_dir = normalized_dir
        self._sample_rate_hz = float(sample_rate_hz)
        self._channel_names = tuple(channel_names)
        self._window_size = window_size
        self._step = step
        self._allow_partial_tail = allow_partial_tail

        self._signals = np.empty((0, len(self._channel_names)), dtype=np.float32)
        self._cursor = 0

    def append(self, signals: np.ndarray) -> int:
        """Append signal samples to the buffer.

        Args:
            signals: 2D array of shape (samples, channels).

        Returns:
            Total number of samples currently stored in the buffer.

        Raises:
            ValueError: If the array is not 2D or its channel count does not match.
        """
        array = np.asarray(signals, dtype=np.float32)
        if array.ndim != 2:
            raise ValueError("signals must be a 2D array of shape (samples, channels)")
        if array.shape[1] != len(self._channel_names):
            raise ValueError("signals channel count must match channel_names")

        if array.shape[0] == 0:
            return int(self._signals.shape[0])

        if self._signals.shape[0] == 0:
            self._signals = array.copy()
        else:
            self._signals = np.concatenate((self._signals, array), axis=0)
        return int(self._signals.shape[0])

    def next_window(self) -> StreamWindow | None:
        """Extract the next sliding window and advance the cursor by `step`.

        Returns:
            Next `StreamWindow`, or None if no complete (or allowed partial) window is available.
        """
        window = self.peek_window()
        if window is None:
            return None
        self._cursor += self._step
        return window

    def peek_window(self) -> StreamWindow | None:
        """Return the next sliding window without advancing the cursor.

        Returns:
            Next `StreamWindow`, or None if insufficient samples are buffered.
        """
        total = int(self._signals.shape[0])
        if self._cursor >= total:
            return None

        end = self._cursor + self._window_size
        if end <= total:
            slice_view = self._signals[self._cursor : end]
            is_final = end == total and not self._allow_partial_tail
            return StreamWindow(
                record_id=self._record_id,
                pn_dir=self._pn_dir,
                sample_rate_hz=self._sample_rate_hz,
                channel_names=self._channel_names,
                start_sample=self._cursor,
                end_sample=end,
                signals=slice_view,
                is_final=is_final,
            )

        if not self._allow_partial_tail:
            return None

        tail_view = self._signals[self._cursor : total]
        return StreamWindow(
            record_id=self._record_id,
            pn_dir=self._pn_dir,
            sample_rate_hz=self._sample_rate_hz,
            channel_names=self._channel_names,
            start_sample=self._cursor,
            end_sample=total,
            signals=tail_view,
            is_final=True,
        )

    def reset(self, *, clear_signals: bool = False) -> None:
        """Reset the cursor to sample 0, optionally discarding buffered samples.

        Args:
            clear_signals: If True, empties the underlying signal array as well.
        """
        self._cursor = 0
        if clear_signals:
            self._signals = np.empty((0, len(self._channel_names)), dtype=np.float32)

    def status(self) -> BufferStatus:
        """Return current cursor and sample count metrics.

        Returns:
            Read-only `BufferStatus` snapshot.
        """
        total = int(self._signals.shape[0])
        exhausted = self.peek_window() is None
        return BufferStatus(
            record_id=self._record_id,
            pn_dir=self._pn_dir,
            total_samples=total,
            cursor=self._cursor,
            window_size=self._window_size,
            step=self._step,
            exhausted=exhausted,
        )

    # endregion


# endregion