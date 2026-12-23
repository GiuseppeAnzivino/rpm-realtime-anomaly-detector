"""API LAYER (SCHEMAS)
    Description: Request and response schemas for the Ingestion-Service HTTP API.
    Responsibility: Defines Pydantic models and domain-to-API conversions for records, patients, and seeding.
    Independence: Depends only on Pydantic and business domain/service types.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
from pydantic import BaseModel, computed_field

# Business layer
from business.models import DatasetRecord, SignalInfo
from business.services import SeedProgress

# endregion

# region Record Schemas


class SignalInfoResponse(BaseModel):
    """Serialized signal metadata exposed by the catalog."""

    code: str
    unit: str

    @classmethod
    def from_signal(cls, signal: SignalInfo) -> SignalInfoResponse:
        """Build a response schema from a SignalInfo domain object."""
        return cls(code=signal.code, unit=signal.unit)


class DatasetRecordResponse(BaseModel):
    """Serialized dataset record metadata shown in the UI dropdown."""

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
        """Compute recording duration in seconds from sample count and sample rate."""
        if self.sample_rate_hz <= 0:
            return 0.0
        return self.sample_count / self.sample_rate_hz

    @classmethod
    def from_record(cls, record: DatasetRecord) -> DatasetRecordResponse:
        """Build a response schema from a DatasetRecord domain object."""
        return cls(
            record=record.record,
            dataset_source=record.dataset_source,
            title=record.title,
            description=record.description,
            signals=[SignalInfoResponse.from_signal(sig) for sig in record.signals],
            sample_rate_hz=record.sample_rate_hz,
            sample_count=record.sample_count,
            annotations=record.annotations,
        )


# endregion

# region Seed Schemas


class SeedProgressResponse(BaseModel):
    """Serialized snapshot of the background catalog seeding job."""

    status: str = "idle"
    current_source: str | None = None
    processed: int = 0
    total: int = 0
    seeded_count: int = 0
    skipped_count: int = 0
    error: str | None = None

    @classmethod
    def from_progress(cls, progress: SeedProgress) -> SeedProgressResponse:
        """Build a response schema from a SeedProgress snapshot."""
        if progress.running:
            status = "running"
        elif progress.error:
            status = "failed"
        elif progress.total > 0 and progress.processed >= progress.total:
            status = "completed"
        else:
            status = "idle"

        return cls(
            status=status,
            current_source=progress.current_source,
            processed=progress.processed,
            total=progress.total,
            seeded_count=progress.seeded_count,
            skipped_count=progress.skipped_count,
            error=progress.error,
        )


# endregion