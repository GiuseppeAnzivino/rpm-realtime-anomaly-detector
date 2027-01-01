"""API SCHEMAS (INGESTION)
    Description: Pydantic request/response contracts for ingestion replay and streaming.
    Responsibility: Validates start parameters and serializes buffer, replay status, and signal windows.
    Independence: Depends only on Pydantic and standard library types; no service or DB coupling.
"""

from __future__ import annotations

# region Import

from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field

# endregion

# region Request Schemas


class IngestionStartRequest(BaseModel):
    """Optional parameters for starting or configuring a patient replay session."""

    clinician_id: uuid.UUID | None = None
    window_size: int = Field(default=250, ge=1)
    step: int = Field(default=50, ge=1)
    allow_partial_tail: bool = False
    reload: bool = False
    interval_seconds: float = Field(default=0.4, ge=0.0)
    max_windows: int | None = Field(default=None, ge=1)


# endregion

# region Response Schemas


class BufferStatusResponse(BaseModel):
    """Serialized snapshot of a StreamBuffer cursor and exhaustion state."""

    model_config = ConfigDict(from_attributes=True)

    record_id: str
    pn_dir: str
    total_samples: int
    cursor: int
    window_size: int
    step: int
    exhausted: bool


class ReplayStatusResponse(BaseModel):
    """Serialized snapshot of the background replay task and buffer metrics."""

    model_config = ConfigDict(from_attributes=True)

    patient_id: uuid.UUID
    running: bool
    emitted_windows: int
    buffer: BufferStatusResponse | None = None


class StreamWindowMessage(BaseModel):
    """JSON-serializable signal window payload for real-time consumer channels."""

    record_id: str
    pn_dir: str
    sample_rate_hz: float
    channel_names: tuple[str, ...]
    start_sample: int
    end_sample: int
    is_final: bool = False
    signals: list[list[float]]

    @classmethod
    def from_domain(cls, window: Any) -> StreamWindowMessage:
        """Convert a StreamWindow dataclass (with numpy array signals) into a schema."""
        signals_array = window.signals
        signals_list = (
            signals_array.tolist() if hasattr(signals_array, "tolist") else list(signals_array)
        )
        return cls(
            record_id=window.record_id,
            pn_dir=window.pn_dir,
            sample_rate_hz=window.sample_rate_hz,
            channel_names=tuple(window.channel_names),
            start_sample=window.start_sample,
            end_sample=window.end_sample,
            is_final=bool(window.is_final),
            signals=signals_list,
        )


# endregion