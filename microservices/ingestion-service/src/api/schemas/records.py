"""API LAYER (RECORD SCHEMAS)
    Description: Response bodies of the dataset record endpoint.
    Responsibility: Serializes a dataset record with the data shown in the record dropdown, including its duration.
    Independence: Depends only on Pydantic; the business model is imported only for type checking.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from typing import TYPE_CHECKING

# Third party
from pydantic import BaseModel

# Business layer
if TYPE_CHECKING:
    from business.models import DatasetRecord

#endregion

#region Response

class SignalInfoResponse(BaseModel):
    """A signal of a dataset record."""

    code: str
    unit: str


class DatasetRecordResponse(BaseModel):
    """A dataset record as returned by the API."""

    record: str
    dataset_source: str
    title: str
    description: str
    signals: list[SignalInfoResponse]
    sample_rate_hz: float
    sample_count: int
    duration_seconds: float
    annotations: str | None

    @classmethod
    def from_record(cls, record: DatasetRecord) -> DatasetRecordResponse:
        """Build the response from a dataset record.

        Args:
            record: Record metadata from the catalog.

        Returns:
            The serializable response, with the duration in seconds rounded to one decimal.
        """
        duration = record.sample_count / record.sample_rate_hz if record.sample_rate_hz > 0 else 0.0
        return cls(
            record=record.record,
            dataset_source=record.dataset_source,
            title=record.title,
            description=record.description,
            signals=[SignalInfoResponse(code=signal.code, unit=signal.unit) for signal in record.signals],
            sample_rate_hz=record.sample_rate_hz,
            sample_count=record.sample_count,
            duration_seconds=round(duration, 1),
            annotations=record.annotations,
        )

#endregion