"""BUSINESS LAYER (DATASET MODELS)
    Description: Metadata of the dataset records offered by the catalog.
    Responsibility: Describes a record and its signals as immutable value objects.
    Independence: Plain dataclasses, no dependency on other layers.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from dataclasses import dataclass

#endregion

#region Value Objects

@dataclass(frozen=True, slots=True)
class SignalInfo:
    """A signal (channel) available in a dataset record.

    Attributes:
        code: Channel code, e.g. "MLII".
        unit: Measurement unit, e.g. "mV".
    """

    code: str
    unit: str


@dataclass(frozen=True, slots=True)
class DatasetRecord:
    """A record supported by the catalog.

    Attributes:
        record: Unique record identifier in the catalog, e.g. "100".
        dataset_source: Dataset the record belongs to, e.g. "MIT-BIH Arrhythmia".
        title: Short human-readable title.
        description: Longer description shown to the administrator.
        signals: Signals available in the record.
        sample_rate_hz: Sampling frequency read from the record header.
        sample_count: Number of samples read from the record header.
        annotations: Kind of labels provided by the record, if any.
    """

    record: str
    dataset_source: str
    title: str
    description: str
    signals: tuple[SignalInfo, ...]
    sample_rate_hz: float
    sample_count: int
    annotations: str | None = None

    @property
    def signal_codes(self) -> frozenset[str]:
        """Return the codes of the available signals."""
        return frozenset(signal.code for signal in self.signals)

#endregion