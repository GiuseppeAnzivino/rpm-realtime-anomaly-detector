"""API LAYER (RECORD SCHEMAS)
    Description: Request and response schemas for the dataset record and seeding endpoints.
    Responsibility: Defines Pydantic models for catalog records, signal metadata, and seed progress.
    Independence: Depends only on Pydantic and the Python standard library; zero coupling to business, data, or integration layers.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from typing import Any

# Third party
from pydantic import BaseModel, ConfigDict, computed_field, model_validator

# endregion

# region Record Schemas


class SignalInfoResponse(BaseModel):
    """Serialized signal metadata exposed by the catalog."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    unit: str


class DatasetRecordResponse(BaseModel):
    """Serialized dataset record metadata shown in the UI dropdown."""

    model_config = ConfigDict(from_attributes=True)

    record: str
    dataset_source: str
    title: str
    description: str
    signals: list[SignalInfoResponse]
    sample_rate_hz: float
    sample_count: int
    annotations: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def duration_seconds(self) -> float:
        """Compute recording duration in seconds from sample count and sample rate.

        Returns:
            Recording duration in seconds, or 0.0 when sample rate is non-positive.
        """
        if self.sample_rate_hz <= 0:
            return 0.0
        return self.sample_count / self.sample_rate_hz


# endregion

# region Seed Schemas


class SeedProgressResponse(BaseModel):
    """Serialized snapshot of the background catalog seeding job."""

    model_config = ConfigDict(from_attributes=True)

    status: str = "idle"
    current_source: str | None = None
    processed: int = 0
    total: int = 0
    seeded_count: int = 0
    skipped_count: int = 0
    error: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_progress_source(cls, data: Any) -> Any:
        """Derive status from a SeedProgress-like object when status is absent."""
        if isinstance(data, dict) or hasattr(data, "status"):
            return data

        running = bool(getattr(data, "running", False))
        error = getattr(data, "error", None)
        processed = getattr(data, "processed", 0)
        total = getattr(data, "total", 0)

        if running:
            status = "running"
        elif error:
            status = "failed"
        elif total > 0 and processed >= total:
            status = "completed"
        else:
            status = "idle"

        return {
            "status": status,
            "current_source": getattr(data, "current_source", None),
            "processed": processed,
            "total": total,
            "seeded_count": getattr(data, "seeded_count", 0),
            "skipped_count": getattr(data, "skipped_count", 0),
            "error": error,
        }


# endregion
