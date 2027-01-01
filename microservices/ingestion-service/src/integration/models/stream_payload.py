"""INTEGRATION LAYER (STREAM SIGNAL MODELS)
    Description: Payload contracts for WFDB signal arrays retrieved for replay.
    Responsibility: Represents raw physiological signal buffers and sampling metadata without transport logic.
    Independence: Depends on numpy dataclasses and typing primitives.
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
class FetchedSignalPayload:
    """Raw signal arrays retrieved from a WFDB record for in-memory replay."""

    record_id: str
    pn_dir: str
    sample_rate_hz: float
    channel_names: tuple[str, ...]
    signals: np.ndarray  # shape: (samples, channels), dtype float32

    def __post_init__(self) -> None:
        """Validate basic signal array and metadata invariants."""
        if not self.record_id.strip():
            raise ValueError("record_id must be a non-empty string")
        if not self.pn_dir.strip():
            raise ValueError("pn_dir must be a non-empty string")
        if self.sample_rate_hz <= 0:
            raise ValueError("sample_rate_hz must be > 0")
        if self.signals.ndim != 2:
            raise ValueError("signals must be a 2D array of shape (samples, channels)")
        if self.signals.shape[1] != len(self.channel_names):
            raise ValueError("channel_names length must match signals channel count")


# endregion