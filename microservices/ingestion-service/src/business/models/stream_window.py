"""BUSINESS MODELS (STREAM WINDOW)
    Description: Immutable snapshot contracts for sliding-window clinical signal replay.
    Responsibility: Defines read-only window payloads and cursor status snapshots.
    Independence: Depends only on standard library dataclasses/typing and numpy.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import dataclass

# Third party
import numpy as np

# endregion

# region Models


@dataclass(frozen=True, slots=True)
class StreamWindow:
    """Snapshot of a sliding signal window emitted from the buffer."""

    record_id: str
    pn_dir: str
    sample_rate_hz: float
    channel_names: tuple[str, ...]
    start_sample: int
    end_sample: int
    signals: np.ndarray  # shape: (window_samples, channels), dtype float32
    is_final: bool = False


@dataclass(frozen=True, slots=True)
class BufferStatus:
    """Read-only cursor and capacity metrics for a stream buffer."""

    record_id: str
    pn_dir: str
    total_samples: int
    cursor: int
    window_size: int
    step: int
    exhausted: bool


# endregion