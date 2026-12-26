"""BUSINESS LAYER (CATALOG SEED SERVICE)
    Description: Orchestrates on-demand and background catalog seeding from PhysioNet.
    Responsibility: Manages seed concurrency, progress snapshots, DTO mapping, and batched upserts.
    Independence: Depends on business DTOs, integration PhysioNetClient/models, data CatalogRepository, and SQLAlchemy Session.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

# Third-party
from sqlalchemy.orm import Session

# Business layer
from business.dto import CatalogUpsertRow, to_catalog_upsert_row

# Data layer
from data.repositories import CatalogRepository

# Integration layer
from integration.models import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    DiscoveredRecord,
    HeaderFetchResult,
)
from integration.physionet_client import PhysioNetClient

# endregion

logger = logging.getLogger(__name__)

DEFAULT_SEED_BATCH_SIZE = 25

# region Progress


@dataclass(slots=True)
class SeedProgress:
    """Snapshot of catalog seeding progress."""

    current_source: str | None = None
    processed: int = 0
    total: int = 0
    seeded_count: int = 0
    skipped_count: int = 0
    running: bool = False
    error: str | None = None


# endregion

# region Service


class CatalogSeedService:
    """Coordinator for background and synchronous PhysioNet catalog seeding."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        client: PhysioNetClient | None = None,
        sources: tuple[DatasetSourceConfig, ...] = DEFAULT_SOURCES,
        *,
        batch_size: int = DEFAULT_SEED_BATCH_SIZE,
    ) -> None:
        """Initialize the seed coordinator.

        Args:
            session_factory: Callable returning a new SQLAlchemy session per seed run.
            client: Optional PhysioNetClient override; created from sources when None.
            sources: Default dataset source configurations to discover and seed.
            batch_size: Number of records processed and flushed per batch.

        Raises:
            ValueError: If batch_size is less than 1.
        """
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")

        self._session_factory = session_factory
        self._client = client or PhysioNetClient(sources=sources)
        self._sources = sources
        self._batch_size = batch_size

        self._progress_lock = threading.Lock()
        self._seed_lock = threading.Lock()
        self._progress = SeedProgress()
        self._seed_thread: threading.Thread | None = None

    # region Seeding

    def start_seed(
        self,
        sources: tuple[DatasetSourceConfig, ...] | None = None,
        *,
        commit: bool = True,
        batch_size: int | None = None,
        max_workers: int | None = None,
    ) -> SeedProgress:
        """Start catalog seeding in a background thread if not already running.

        Args:
            sources: Optional dataset sources override; uses default sources when None.
            commit: Whether to commit each batch transaction.
            batch_size: Optional override for the number of records per batch.
            max_workers: Optional maximum number of worker threads for header fetching.

        Returns:
            A snapshot of the current or newly started SeedProgress state.
        """
        with self._progress_lock:
            if self._progress.running or self._seed_lock.locked():
                return replace(self._progress)

            active_sources = sources if sources is not None else self._sources
            self._progress = SeedProgress(
                current_source=active_sources[0].pn_dir if active_sources else None,
                running=True,
                error=None,
            )
            snapshot = replace(self._progress)

            thread = threading.Thread(
                target=self._run_seed_in_background,
                kwargs={
                    "sources": active_sources,
                    "commit": commit,
                    "batch_size": batch_size,
                    "max_workers": max_workers,
                },
                name="record-service-seed",
                daemon=True,
            )
            self._seed_thread = thread

        thread.start()
        return snapshot

    def get_seed_status(self) -> SeedProgress:
        """Return a thread-safe snapshot of the current catalog seeding progress.

        Returns:
            A copy of the latest SeedProgress snapshot.
        """
        with self._progress_lock:
            return replace(self._progress)

    def seed_catalog(
        self,
        sources: tuple[DatasetSourceConfig, ...] | None = None,
        *,
        commit: bool = True,
        batch_size: int | None = None,
        max_workers: int | None = None,
    ) -> tuple[int, SeedProgress]:
        """Discover, fetch, map, and upsert PhysioNet records into the catalog in batches.

        Args:
            sources: Optional dataset sources override; uses default sources when None.
            commit: Whether to commit each batch transaction.
            batch_size: Optional override for the number of records fetched and flushed per batch.
            max_workers: Optional maximum number of worker threads for header fetching.

        Returns:
            Tuple containing the total number of written rows and the final SeedProgress snapshot.

        Raises:
            ValueError: If the effective batch size is less than 1.
            RuntimeError: If a seeding operation is already in progress.
            Exception: Re-raises any unexpected error encountered during discovery, fetching, or persistence.
        """
        effective_batch_size = batch_size if batch_size is not None else self._batch_size
        if effective_batch_size < 1:
            raise ValueError("batch_size must be >= 1")

        if not self._seed_lock.acquire(blocking=False):
            raise RuntimeError("Catalog seed is already in progress")

        active_sources = sources if sources is not None else self._sources
        progress = SeedProgress(
            current_source=active_sources[0].pn_dir if active_sources else None,
            running=True,
            error=None,
        )
        self._publish_progress(progress)

        session: Session | None = None
        try:
            discovered = self._client.discover_records(active_sources)
            if not discovered and active_sources:
                raise RuntimeError("No records discovered from configured PhysioNet sources")
            progress.total = len(discovered)
            self._publish_progress(progress)

            session = self._session_factory()
            repo = CatalogRepository(session)
            existing_keys = {(str(ds), str(rec)) for ds, rec in repo.list_existing_keys()}
            pending = self._filter_pending(discovered, existing_keys, progress)
            self._publish_progress(progress)

            seeded_count = 0
            for start in range(0, len(pending), effective_batch_size):
                chunk = pending[start : start + effective_batch_size]
                results = self._client.fetch_headers(chunk, max_workers=max_workers)
                seeded_count += self._upsert_results(
                    session,
                    repo,
                    results,
                    existing_keys,
                    progress,
                    batch_size=effective_batch_size,
                    commit=commit,
                )
                self._publish_progress(progress)

            progress.current_source = None
            progress.processed = progress.total
            progress.seeded_count = seeded_count
            progress.running = False
            progress.error = None
            self._publish_progress(progress)
            return seeded_count, replace(progress)
        except Exception as exc:
            if session is not None and commit:
                session.rollback()
            progress.running = False
            progress.error = str(exc)
            self._publish_progress(progress)
            raise
        finally:
            if session is not None:
                session.close()
            self._seed_lock.release()

    def _run_seed_in_background(
        self,
        *,
        sources: tuple[DatasetSourceConfig, ...],
        commit: bool,
        batch_size: int | None,
        max_workers: int | None,
    ) -> None:
        """Execute seed_catalog inside a worker thread and log any failure.

        Args:
            sources: Dataset source configurations to seed.
            commit: Whether to commit each batch transaction.
            batch_size: Optional override for the number of records per batch.
            max_workers: Optional maximum number of worker threads for header fetching.
        """
        try:
            self.seed_catalog(
                sources=sources,
                commit=commit,
                batch_size=batch_size,
                max_workers=max_workers,
            )
        except Exception:
            logger.exception("Background catalog seed failed")

    # endregion

    # region Helpers Methods

    def _publish_progress(self, progress: SeedProgress) -> None:
        """Store a thread-safe copy of the latest progress snapshot.

        Args:
            progress: Progress instance to copy into shared state.
        """
        with self._progress_lock:
            self._progress = replace(progress)

    @staticmethod
    def _filter_pending(
        discovered: dict[tuple[str, str], DiscoveredRecord],
        existing_keys: set[tuple[str, str]],
        progress: SeedProgress,
    ) -> list[DiscoveredRecord]:
        """Separate already-persisted records from entries requiring header reads.

        Args:
            discovered: Mapping of `(dataset_code, record_id)` to discovered records.
            existing_keys: Set of `(dataset_code, record_id)` pairs already in the catalog.
            progress: Progress snapshot updated with processed and skipped counts.

        Returns:
            List of discovered records that still require header fetching.
        """
        pending: list[DiscoveredRecord] = []
        for key, entry in discovered.items():
            if key in existing_keys:
                progress.processed += 1
                progress.skipped_count += 1
                continue
            pending.append(entry)
        return pending

    def _upsert_results(
        self,
        session: Session,
        repo: CatalogRepository,
        results: list[HeaderFetchResult],
        existing_keys: set[tuple[str, str]],
        progress: SeedProgress,
        *,
        batch_size: int,
        commit: bool,
    ) -> int:
        """Map valid fetch results into DTOs and flush them in batches.

        Args:
            session: Active SQLAlchemy session for the current seed run.
            repo: Catalog repository bound to `session`.
            results: Header fetch outcomes to validate and persist.
            existing_keys: Cache of keys already persisted in the database.
            progress: Progress snapshot updated as records and batches are processed.
            batch_size: Maximum number of rows accumulated before flushing.
            commit: Whether to commit each flushed batch.

        Returns:
            Total number of rows reported as written across all batches.
        """
        seeded_count = 0
        batch: list[CatalogUpsertRow] = []

        for result in results:
            progress.current_source = result.entry.pn_dir
            progress.processed += 1

            if not result.ok or result.record is None:
                progress.skipped_count += 1
                logger.warning(
                    "Record %s skipped during seed: header unreadable",
                    result.entry.record,
                )
                continue

            batch.append(to_catalog_upsert_row(result.entry.pn_dir, result.record))
            if len(batch) >= batch_size:
                written = self._flush_batch(session, repo, batch, existing_keys, commit=commit)
                seeded_count += written
                progress.seeded_count += written
                self._publish_progress(progress)
                batch.clear()

        if batch:
            written = self._flush_batch(session, repo, batch, existing_keys, commit=commit)
            seeded_count += written
            progress.seeded_count += written
            self._publish_progress(progress)
            batch.clear()

        return seeded_count

    @staticmethod
    def _flush_batch(
        session: Session,
        repo: CatalogRepository,
        batch: list[CatalogUpsertRow],
        existing_keys: set[tuple[str, str]],
        *,
        commit: bool,
    ) -> int:
        """Persist a batch of DTO rows and update the known-keys cache.

        Args:
            session: Active SQLAlchemy session for the current seed run.
            repo: Catalog repository bound to `session`.
            batch: DTO rows to upsert in this batch.
            existing_keys: Cache of `(dataset_code, record_id)` pairs updated on success.
            commit: Whether to commit the session after upserting the batch.

        Returns:
            Number of rows reported as written by the repository.

        Raises:
            Exception: Rolls back the session (when `commit` is True) and re-raises any persistence error.
        """
        start = time.perf_counter()
        payload = [row.as_dict() for row in batch]
        try:
            written = repo.upsert_many(payload)
            if commit:
                session.commit()
            existing_keys.update((row.dataset_code, row.record_id) for row in batch)
            logger.debug(
                "Flushed %d rows (written=%d) in %.2f ms",
                len(batch),
                written,
                (time.perf_counter() - start) * 1000,
            )
            return written
        except Exception:
            if commit:
                session.rollback()
            raise

    # endregion

# endregion