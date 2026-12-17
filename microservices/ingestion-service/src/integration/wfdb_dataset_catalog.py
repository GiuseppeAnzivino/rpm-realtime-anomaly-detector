"""INTEGRATION LAYER (WFDB DATASET CATALOG)
    Description: Catalog of dataset records backed by the database and seeded from PhysioNet via WFDB.
    Responsibility: Seeds record headers from PhysioNet into the catalog repository and serves
    catalog lookups/listings from the local database.
    Independence: Depends on business models, data models/repositories, application exceptions,
    SQLAlchemy Session, and the wfdb library.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import logging
import re
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any

# Third party
import wfdb
from sqlalchemy.orm import Session

# Business layer
from business.models import DatasetRecord, SignalInfo

# Data layer
from data.models import DatasetCatalogRecord
from data.repositories import CatalogRepository

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

# endregion

logger = logging.getLogger(__name__)

_BIDMC_NUMERIC_PATTERN = re.compile(r"^bidmc\d+n$", re.IGNORECASE)
_WFDB_READ_EXCEPTIONS = (OSError, ValueError, RuntimeError)
DEFAULT_SEED_BATCH_SIZE = 25
DEFAULT_HEADER_WORKERS = 8

# region Supported Sources


@dataclass(frozen=True, slots=True)
class DatasetSourceConfig:
    """Configuration of a PhysioNet directory used during catalog seeding."""

    pn_dir: str
    dataset_source: str
    description_prefix: str
    default_annotations: str | None = None
    max_records: int | None = None


@dataclass(frozen=True, slots=True)
class _DiscoveredRecord:
    """Record discovered from a PhysioNet directory before header inspection."""

    record: str
    pn_dir: str
    dataset_source: str
    title: str
    description: str
    annotations: str | None


DEFAULT_SOURCES: tuple[DatasetSourceConfig, ...] = (
    DatasetSourceConfig(
        pn_dir="mitdb",
        dataset_source="MIT-BIH Arrhythmia",
        description_prefix="PhysioNet MIT-BIH Arrhythmia recording",
        default_annotations="WFDB annotations (when available)",
        max_records=None,
    ),
    DatasetSourceConfig(
        pn_dir="bidmc",
        dataset_source="BIDMC PPG and Respiration",
        description_prefix="PhysioNet BIDMC PPG and Respiration recording",
        default_annotations="Breath annotations / companion numerics",
        max_records=None,
    ),
)

# endregion

# region Catalog


class WfdbDatasetCatalog:
    """Database-backed catalog with online WFDB header seeding support."""

    def __init__(
        self,
        session: Session | None = None,
        sources: tuple[DatasetSourceConfig, ...] = DEFAULT_SOURCES,
        *,
        session_factory: Callable[[], Session] | None = None,
        batch_size: int = DEFAULT_SEED_BATCH_SIZE,
        max_workers: int = DEFAULT_HEADER_WORKERS,
    ) -> None:
        """Initialize the catalog with a session factory or a single session."""
        if session_factory is None and session is None:
            raise ValueError("Either session_factory or session must be provided")
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if max_workers < 1:
            raise ValueError("max_workers must be >= 1")

        self._session_factory = session_factory
        self._fixed_session = session
        self._sources = sources
        self._batch_size = batch_size
        self._max_workers = max_workers

    def _open_session(self) -> tuple[Session, bool]:
        """Return a session and whether the caller must close it."""
        if self._session_factory is not None:
            return self._session_factory(), True
        assert self._fixed_session is not None
        return self._fixed_session, False

    @staticmethod
    def _load_existing_keys(repo: CatalogRepository) -> set[tuple[str, str]]:
        """Load (dataset_code, record_id) pairs already persisted in the catalog."""
        if hasattr(repo, "list_existing_keys"):
            raw_keys = repo.list_existing_keys()
            if isinstance(raw_keys, Iterable) and not isinstance(raw_keys, (str, bytes)):
                return {(str(ds), str(rec)) for ds, rec in raw_keys}

        existing: set[tuple[str, str]] = set()
        for row in repo.list_all():
            ds = getattr(row, "dataset_code", None)
            rec = getattr(row, "record_id", None)
            if ds and rec:
                existing.add((str(ds), str(rec)))
        return existing

    def _flush_batch(
        self,
        session: Session,
        repo: CatalogRepository,
        batch: list[dict[str, Any]],
        *,
        commit: bool,
    ) -> int:
        """Persist a single batch of catalog rows and commit if requested."""
        if not batch:
            return 0

        start = time.perf_counter()
        batch_len = len(batch)
        try:
            written = repo.upsert_many(batch)
            if commit:
                session.commit()
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.debug(
                "Flushed batch of %d rows (written=%d, commit=%s) in %.2f ms",
                batch_len,
                written,
                commit,
                elapsed_ms,
            )
            return written
        except Exception:
            if commit:
                session.rollback()
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.warning(
                "Failed flushing batch of %d rows after %.2f ms",
                batch_len,
                elapsed_ms,
            )
            raise

    def seed_from_physionet(
        self,
        sources: tuple[DatasetSourceConfig, ...] | None = None,
        *,
        commit: bool = True,
        on_progress: Callable[..., None] | None = None,
        batch_size: int | None = None,
        max_workers: int | None = None,
    ) -> int:
        """Discover records on PhysioNet, skip existing ones, read headers concurrently, and upsert in batches."""
        seed_start = time.perf_counter()
        effective_batch_size = batch_size if batch_size is not None else self._batch_size
        if effective_batch_size < 1:
            raise ValueError("batch_size must be >= 1")

        effective_workers = max_workers if max_workers is not None else self._max_workers
        if effective_workers < 1:
            raise ValueError("max_workers must be >= 1")

        active_sources = sources if sources is not None else self._sources

        discover_start = time.perf_counter()
        discovered = self._discover_records(active_sources)
        discover_ms = (time.perf_counter() - discover_start) * 1000
        total = len(discovered)

        processed = 0
        seeded_count = 0
        skipped_count = 0
        header_read_s = 0.0
        flush_s = 0.0
        batch: list[dict[str, Any]] = []

        if on_progress is not None:
            on_progress(
                current_source=active_sources[0].pn_dir if active_sources else None,
                processed=0,
                total=total,
                seeded_count=0,
                skipped_count=0,
            )

        session, should_close = self._open_session()
        try:
            repo = CatalogRepository(session)

            keys_start = time.perf_counter()
            existing_keys = self._load_existing_keys(repo)
            keys_ms = (time.perf_counter() - keys_start) * 1000

            pending_entries: list[_DiscoveredRecord] = []
            for key, entry in discovered.items():
                if key in existing_keys:
                    processed += 1
                    skipped_count += 1
                    if on_progress is not None:
                        on_progress(
                            current_source=entry.pn_dir,
                            processed=processed,
                            total=total,
                            seeded_count=seeded_count,
                            skipped_count=skipped_count,
                        )
                else:
                    pending_entries.append(entry)

            if pending_entries:
                workers = min(effective_workers, len(pending_entries))
                header_start = time.perf_counter()
                with ThreadPoolExecutor(max_workers=workers) as executor:
                    futures = {
                        executor.submit(self._read_header, entry): entry
                        for entry in pending_entries
                    }
                    try:
                        for future in as_completed(futures):
                            entry = futures[future]
                            processed += 1
                            try:
                                domain_record = future.result()
                                batch.append(self._to_catalog_row(entry, domain_record))
                            except DatasetUnreadableError:
                                skipped_count += 1
                                logger.warning(
                                    "Record %s skipped during seed: header unreadable",
                                    entry.record,
                                )

                            if len(batch) >= effective_batch_size:
                                flush_start = time.perf_counter()
                                seeded_count += self._flush_batch(
                                    session,
                                    repo,
                                    batch,
                                    commit=commit,
                                )
                                flush_s += time.perf_counter() - flush_start
                                existing_keys.update(
                                    (str(row["dataset_code"]), str(row["record_id"]))
                                    for row in batch
                                )
                                batch.clear()

                            if on_progress is not None:
                                on_progress(
                                    current_source=entry.pn_dir,
                                    processed=processed,
                                    total=total,
                                    seeded_count=seeded_count + len(batch),
                                    skipped_count=skipped_count,
                                )
                    except Exception:
                        for pending_future in futures:
                            pending_future.cancel()
                        raise
                header_read_s = time.perf_counter() - header_start

            if batch:
                flush_start = time.perf_counter()
                seeded_count += self._flush_batch(
                    session,
                    repo,
                    batch,
                    commit=commit,
                )
                flush_s += time.perf_counter() - flush_start
                existing_keys.update(
                    (str(row["dataset_code"]), str(row["record_id"])) for row in batch
                )
                batch.clear()

            if on_progress is not None:
                on_progress(
                    current_source=None,
                    processed=total,
                    total=total,
                    seeded_count=seeded_count,
                    skipped_count=skipped_count,
                )

            total_s = time.perf_counter() - seed_start
            logger.info(
                "Catalog seed finished in %.3fs (discover=%.2fms, existing_keys=%.2fms, "
                "headers=%.3fs, flush=%.3fs, workers=%d, total=%d, seeded=%d, skipped=%d, batch_size=%d)",
                total_s,
                discover_ms,
                keys_ms,
                header_read_s,
                flush_s,
                effective_workers,
                total,
                seeded_count,
                skipped_count,
                effective_batch_size,
            )
            return seeded_count
        finally:
            if should_close:
                session.close()

    def list_records(self) -> tuple[DatasetRecord, ...]:
        """Return all catalog records stored in the local database."""
        session, should_close = self._open_session()
        try:
            repo = CatalogRepository(session)
            db_records = repo.list_all()
            return tuple(self._to_domain_record(row) for row in db_records)
        finally:
            if should_close:
                session.close()

    def get_record(self, record: str) -> DatasetRecord:
        """Return metadata for a single record from the local database."""
        session, should_close = self._open_session()
        try:
            repo = CatalogRepository(session)
            if hasattr(repo, "get_by_record_id"):
                row = repo.get_by_record_id(record)
                if row is not None:
                    return self._to_domain_record(row)
            else:
                for candidate in repo.list_all():
                    if candidate.record_id == record:
                        return self._to_domain_record(candidate)

            raise DatasetRecordNotFoundError(f"Record {record} is not in the catalog")
        finally:
            if should_close:
                session.close()

    @staticmethod
    def _is_excluded_record(pn_dir: str, record_id: str) -> bool:
        """Return True for records that should not be exposed in the selectable catalog."""
        if pn_dir.lower() == "bidmc" and _BIDMC_NUMERIC_PATTERN.match(record_id):
            return True
        return False

    @classmethod
    def _discover_records(
        cls,
        sources: tuple[DatasetSourceConfig, ...],
    ) -> dict[tuple[str, str], _DiscoveredRecord]:
        """Discover record identifiers from configured PhysioNet directories."""
        found: dict[tuple[str, str], _DiscoveredRecord] = {}

        for source in sources:
            try:
                record_names = wfdb.get_record_list(source.pn_dir)
            except _WFDB_READ_EXCEPTIONS as error:
                logger.warning(
                    "Failed to list records from PhysioNet directory '%s': %s",
                    source.pn_dir,
                    error,
                )
                continue

            if not record_names:
                logger.warning(
                    "No records returned for PhysioNet directory '%s'",
                    source.pn_dir,
                )
                continue

            selected = (
                record_names[: source.max_records]
                if source.max_records is not None
                else record_names
            )

            for raw_name in selected:
                record_id = str(raw_name).strip()
                if not record_id:
                    continue
                if cls._is_excluded_record(source.pn_dir, record_id):
                    continue

                key = (source.pn_dir, record_id)
                if key in found:
                    logger.warning(
                        "Duplicate record id '%s' in '%s'; keeping first occurrence",
                        record_id,
                        source.pn_dir,
                    )
                    continue

                found[key] = _DiscoveredRecord(
                    record=record_id,
                    pn_dir=source.pn_dir,
                    dataset_source=source.dataset_source,
                    title=f"{source.dataset_source} record {record_id}",
                    description=f"{source.description_prefix} ({record_id}).",
                    annotations=source.default_annotations,
                )

        return found

    @staticmethod
    def _read_header(entry: _DiscoveredRecord) -> DatasetRecord:
        """Read header metadata of a single record from PhysioNet via WFDB."""
        try:
            header = wfdb.rdheader(entry.record, pn_dir=entry.pn_dir)
            sig_names = header.sig_name or ()
            sig_units = header.units or ()
            signals = tuple(
                SignalInfo(
                    code=name.strip().rstrip(",").strip(),
                    unit=(unit or "").strip(),
                )
                for name, unit in zip(sig_names, sig_units)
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
        except _WFDB_READ_EXCEPTIONS as error:
            raise DatasetUnreadableError(
                f"Header of record {entry.record} unreadable"
            ) from error

    @staticmethod
    def _to_catalog_row(
        entry: _DiscoveredRecord,
        domain_record: DatasetRecord,
    ) -> dict[str, Any]:
        """Map a discovered entry and domain record into a repository upsert payload."""
        return {
            "dataset_code": entry.pn_dir,
            "dataset_name": domain_record.dataset_source,
            "record_id": domain_record.record,
            "title": domain_record.title,
            "description": domain_record.description,
            "sample_rate_hz": domain_record.sample_rate_hz,
            "sample_count": domain_record.sample_count,
            "annotations": domain_record.annotations,
            "signals": [
                {"code": sig.code, "unit": sig.unit}
                for sig in domain_record.signals
            ],
        }

    @staticmethod
    def _to_domain_record(row: DatasetCatalogRecord) -> DatasetRecord:
        """Convert a database catalog record into a business DatasetRecord."""
        raw_signals = getattr(row, "signals", ()) or ()
        signals = tuple(
            SignalInfo(
                code=item["code"] if isinstance(item, dict) else item.code,
                unit=item.get("unit", "") if isinstance(item, dict) else item.unit,
            )
            for item in raw_signals
        )
        return DatasetRecord(
            record=row.record_id,
            dataset_source=getattr(row, "dataset_name", None) or row.dataset_code,
            title=getattr(row, "title", None) or f"{row.dataset_code} record {row.record_id}",
            description=getattr(row, "description", None) or "",
            signals=signals,
            sample_rate_hz=float(row.sample_rate_hz),
            sample_count=int(row.sample_count),
            annotations=getattr(row, "annotations", None),
        )

# endregion