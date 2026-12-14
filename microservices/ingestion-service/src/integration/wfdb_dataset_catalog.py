"""INTEGRATION LAYER (WFDB DATASET CATALOG)
    Description: Catalog of the dataset records supported by the Ingestion-Service, read from PhysioNet.
    Responsibility: Keeps the fixed list of supported records and reads from each header the signals, the sampling frequency and the number of samples, without downloading the samples; successful reads are kept in memory.
    Independence: Satisfies the DatasetCatalog protocol; depends only on the business models, the application exceptions and the wfdb library.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import logging
from dataclasses import dataclass

# Third party
import wfdb

# Business layer
from business.models import DatasetRecord, SignalInfo

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

#endregion

logger = logging.getLogger(__name__)

#region Supported Records

@dataclass(frozen=True, slots=True)
class _CatalogEntry:
    """Hand-written part of a record: where it is on PhysioNet and how it is described."""

    record: str
    pn_dir: str
    dataset_source: str
    title: str
    description: str
    annotations: str | None


_ENTRIES: tuple[_CatalogEntry, ...] = (
    _CatalogEntry(
        record="100",
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH record 100",
        description="Two-lead ambulatory ECG with arrhythmia beat annotations.",
        annotations="Beat annotations (N, V, A, +)",
    ),
    _CatalogEntry(
        record="bidmc01",
        pn_dir="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        title="BIDMC record bidmc01",
        description="Intensive care recording with respiration, PPG and ECG leads.",
        annotations="Breath annotations only",
    ),
)

#endregion

#region Catalog

class WfdbDatasetCatalog:
    """Fixed catalog of PhysioNet records, whose headers are read on first use."""

    def __init__(self) -> None:
        """Initialize the catalog with an empty cache."""
        self._entries = {entry.record: entry for entry in _ENTRIES}
        self._cache: dict[str, DatasetRecord] = {}

    def list_records(self) -> tuple[DatasetRecord, ...]:
        """Return the supported records whose header can be read.

        Unreadable records are left out of the list and logged.
        """
        records = []
        for entry in self._entries.values():
            try:
                records.append(self._load(entry))
            except DatasetUnreadableError:
                logger.warning("Record %s skipped: header unreadable", entry.record)
        return tuple(records)

    def get_record(self, record: str) -> DatasetRecord:
        """Return the metadata of one record.

        Args:
            record: Record identifier, e.g. "100".

        Returns:
            The record metadata.

        Raises:
            DatasetRecordNotFoundError: If the record is not supported.
            DatasetUnreadableError: If the header of the record cannot be read.
        """
        entry = self._entries.get(record)
        if entry is None:
            raise DatasetRecordNotFoundError(f"Record {record} is not in the catalog")
        return self._load(entry)

    def _load(self, entry: _CatalogEntry) -> DatasetRecord:
        """Return a record from the cache, reading its header the first time.

        Args:
            entry: Catalog entry to load.

        Returns:
            The complete record metadata.

        Raises:
            DatasetUnreadableError: If the header cannot be read.
        """
        if entry.record not in self._cache:
            self._cache[entry.record] = self._read(entry)
        return self._cache[entry.record]

    @staticmethod
    def _read(entry: _CatalogEntry) -> DatasetRecord:
        """Read the header of a record from PhysioNet and merge it with the hand-written fields.

        Args:
            entry: Catalog entry to read.

        Returns:
            The complete record metadata.

        Raises:
            DatasetUnreadableError: If PhysioNet cannot be reached or the header is malformed.
        """
        try:
            header = wfdb.rdheader(entry.record, pn_dir=entry.pn_dir)
            signals = tuple(
                SignalInfo(code=name.strip().rstrip(",").strip(), unit=unit or "")
                for name, unit in zip(header.sig_name, header.units)
            )
            return DatasetRecord(
                record=entry.record,
                dataset_source=entry.dataset_source,
                title=entry.title,
                description=entry.description,
                signals=signals,
                sample_rate_hz=float(header.fs),
                sample_count=int(header.sig_len),
                annotations=entry.annotations,
            )
        except Exception as error:
            raise DatasetUnreadableError(f"Header of record {entry.record} unreadable") from error

#endregion