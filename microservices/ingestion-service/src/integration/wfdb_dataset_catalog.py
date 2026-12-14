"""INTEGRATION LAYER (WFDB DATASET CATALOG)
    Description: Catalog of the dataset records supported by the Ingestion-Service, read from WFDB files.
    Responsibility: Keeps the fixed list of supported records and reads from each .hea header the signals, the sampling frequency and the number of samples, without loading the samples.
    Independence: Satisfies the DatasetCatalog protocol; depends only on the business models, the application exceptions and the wfdb library.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import logging
from dataclasses import dataclass
from pathlib import Path

# Third party
import wfdb

# Business layer
from business.models.dataset import DatasetRecord, SignalInfo

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

#endregion

logger = logging.getLogger(__name__)

#region Supported Records

@dataclass(frozen=True, slots=True)
class _CatalogEntry:
    """Hand-written part of a record: where its files are and how it is described."""

    record: str
    directory: str
    dataset_source: str
    title: str
    description: str
    annotations: str | None


_ENTRIES: tuple[_CatalogEntry, ...] = (
    _CatalogEntry(
        record="100",
        directory="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH record 100",
        description="Two-lead ambulatory ECG with arrhythmia beat annotations.",
        annotations="Beat annotations (N, V, A, +)",
    ),
    _CatalogEntry(
        record="bidmc01",
        directory="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        title="BIDMC record bidmc01",
        description="Intensive care recording with respiration, PPG and ECG leads.",
        annotations="Breath annotations only",
    ),
)

#endregion

#region Catalog

class WfdbDatasetCatalog:
    """Fixed catalog of records whose files are stored under a data directory."""

    def __init__(self, data_dir: Path) -> None:
        """Initialize the catalog.

        Args:
            data_dir: Directory that contains one sub-directory per dataset.
        """
        self._data_dir = Path(data_dir)
        self._entries = {entry.record: entry for entry in _ENTRIES}

    def list_records(self) -> tuple[DatasetRecord, ...]:
        """Return the supported records whose header can be read.

        Unreadable records are left out of the list and logged.
        """
        records = []
        for entry in self._entries.values():
            try:
                records.append(self._read(entry))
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
        return self._read(entry)

    def _read(self, entry: _CatalogEntry) -> DatasetRecord:
        """Read the header of a record and merge it with the hand-written fields.

        Args:
            entry: Catalog entry to read.

        Returns:
            The complete record metadata.

        Raises:
            DatasetUnreadableError: If the header is missing or malformed.
        """
        path = self._data_dir / entry.directory / entry.record
        try:
            header = wfdb.rdheader(str(path))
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