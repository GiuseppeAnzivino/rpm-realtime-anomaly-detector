"""INTEGRATION LAYER (PHYSIONET CLIENT)
    Description: Remote PhysioNet discovery and WFDB header reader client.
    Responsibility: Discovers dataset records and reads WFDB record headers without DB persistence.
    Independence: Depends on wfdb, integration models, business domain models, and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import logging
import random
import time
from collections.abc import Iterable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed

# Third party
import wfdb

# Business layer
from business.models import DatasetRecord, SignalInfo

# Integration models
from integration.models import (
    DEFAULT_SOURCES,
    DatasetSourceConfig,
    DiscoveredRecord,
    HeaderFetchResult,
    is_excluded_record,
)

# Application exceptions
from exceptions import DatasetUnreadableError

# endregion

logger = logging.getLogger(__name__)

_WFDB_READ_EXCEPTIONS = (OSError, ValueError, RuntimeError)
DEFAULT_HEADER_WORKERS = 8
DEFAULT_MAX_RETRIES = 2
DEFAULT_RETRY_BASE_DELAY_S = 0.5

# region Client


class PhysioNetClient:
    """Client responsible for online PhysioNet discovery and WFDB header reads."""

    def __init__(
        self,
        sources: tuple[DatasetSourceConfig, ...] = DEFAULT_SOURCES,
        *,
        max_workers: int = DEFAULT_HEADER_WORKERS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_base_delay_s: float = DEFAULT_RETRY_BASE_DELAY_S,
    ) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be >= 1")
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        if retry_base_delay_s < 0:
            raise ValueError("retry_base_delay_s must be >= 0")

        self._sources = sources
        self._max_workers = max_workers
        self._max_retries = max_retries
        self._retry_base_delay_s = retry_base_delay_s

    # region Discovery

    def discover_records(
        self,
        sources: Iterable[DatasetSourceConfig] | None = None,
    ) -> dict[tuple[str, str], DiscoveredRecord]:
        """Discover record identifiers from configured PhysioNet directories.

        Args:
            sources: Optional override of source configurations to inspect;
                defaults to the configured client sources.

        Returns:
            Mapping from `(pn_dir, record_id)` keys to discovered records.
        """
        found: dict[tuple[str, str], DiscoveredRecord] = {}
        for source in sources if sources is not None else self._sources:
            self._discover_source(source, found)
        return found

    def _discover_source(
        self,
        source: DatasetSourceConfig,
        found: dict[tuple[str, str], DiscoveredRecord],
    ) -> None:
        """Populate `found` with non-excluded records from a single source.

        Args:
            source: PhysioNet directory configuration to query.
            found: Target dictionary mutated in place with discovered records.
        """
        try:
            names = self._call_with_retry(wfdb.get_record_list, source.pn_dir) or []
        except _WFDB_READ_EXCEPTIONS as error:
            logger.warning("Failed to list records from '%s': %s", source.pn_dir, error)
            return

        if not names:
            logger.warning("No records returned for PhysioNet directory '%s'", source.pn_dir)
            return

        selected = names[: source.max_records] if source.max_records is not None else names
        for raw_name in selected:
            record_id = str(raw_name).strip()
            if not record_id:
                continue

            key = (source.pn_dir, record_id)
            if is_excluded_record(source, record_id):
                continue
            if key in found:
                logger.warning(
                    "Duplicate record id '%s' in '%s'; keeping first occurrence",
                    record_id,
                    source.pn_dir,
                )
                continue

            found[key] = DiscoveredRecord(
                record=record_id,
                pn_dir=source.pn_dir,
                dataset_source=source.dataset_source,
                title=f"{source.dataset_source} record {record_id}",
                description=f"{source.description_prefix} ({record_id}).",
                annotations=source.default_annotations,
            )

    # endregion

    # region Header Reading

    def read_header(self, entry: DiscoveredRecord) -> DatasetRecord:
        """Read and map WFDB header metadata for a single discovered record.

        Args:
            entry: Discovered record identifying the PhysioNet directory and record ID.

        Returns:
            Domain DatasetRecord populated with signals, sample rate, and sample count.

        Raises:
            DatasetUnreadableError: If the header cannot be fetched or parsed after retries.
        """
        try:
            header = self._call_with_retry(
                wfdb.rdheader,
                entry.record,
                pn_dir=entry.pn_dir,
            )
            return DatasetRecord(
                record=entry.record,
                dataset_source=entry.dataset_source,
                title=entry.title,
                description=entry.description,
                signals=self._extract_signals(header),
                sample_rate_hz=float(header.fs),
                sample_count=int(header.sig_len),
                annotations=entry.annotations,
            )
        except _WFDB_READ_EXCEPTIONS as error:
            raise DatasetUnreadableError(
                f"Header of record {entry.record} unreadable"
            ) from error

    def fetch_headers(
        self,
        entries: Iterable[DiscoveredRecord],
        *,
        max_workers: int | None = None,
    ) -> list[HeaderFetchResult]:
        """Read headers concurrently for all given entries.

        Args:
            entries: Iterable of discovered records to fetch headers for.
            max_workers: Optional per-call worker limit overriding the client default.

        Returns:
            List of HeaderFetchResult objects preserving per-entry success or error.

        Raises:
            ValueError: If max_workers is less than 1.
        """
        pending = list(entries)
        if not pending:
            return []

        workers = min(max_workers if max_workers is not None else self._max_workers, len(pending))
        if workers < 1:
            raise ValueError("max_workers must be >= 1")

        results: list[HeaderFetchResult] = []
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(self.read_header, entry): entry for entry in pending}
            try:
                for future in as_completed(futures):
                    results.append(self._collect_result(futures[future], future))
            except Exception:
                for pending_future in futures:
                    pending_future.cancel()
                raise
        return results

    @staticmethod
    def _collect_result(
        entry: DiscoveredRecord,
        future: Future[DatasetRecord],
    ) -> HeaderFetchResult:
        """Convert a completed header future into a HeaderFetchResult.

        Args:
            entry: Discovered record associated with the submitted future.
            future: Completed or failing future yielding a DatasetRecord.

        Returns:
            HeaderFetchResult wrapping either the domain record or DatasetUnreadableError.
        """
        try:
            return HeaderFetchResult(entry=entry, record=future.result())
        except DatasetUnreadableError as error:
            return HeaderFetchResult(entry=entry, error=error)

    # endregion

    # region Helper Retrying

    @staticmethod
    def _is_retryable_error(error: Exception) -> bool:
        """Return True if a WFDB/network error is worth retrying.

        Args:
            error: Exception raised during a WFDB operation.

        Returns:
            True if the error is transient and eligible for retry, False otherwise.
        """
        if isinstance(error, (OSError, TimeoutError, ConnectionError)):
            return True
        if isinstance(error, RuntimeError):
            msg = str(error).lower()
            return any(
                token in msg
                for token in ("http", "timeout", "timed out", "502", "503", "504", "429", "connection")
            )
        return False

    def _call_with_retry(self, fn, *args, **kwargs):
        """Execute a callable with exponential backoff and jitter on retryable errors.

        Args:
            fn: Callable to invoke.
            *args: Positional arguments forwarded to fn.
            **kwargs: Keyword arguments forwarded to fn.

        Returns:
            The return value of fn.

        Raises:
            Exception: Re-raises the caught exception if it is not retryable or retries are exhausted.
        """
        attempt = 0
        while True:
            try:
                return fn(*args, **kwargs)
            except _WFDB_READ_EXCEPTIONS as error:
                if attempt >= self._max_retries or not self._is_retryable_error(error):
                    raise
                delay = self._retry_base_delay_s * (2 ** attempt) + random.uniform(0, 0.25)
                logger.warning(
                    "Retry %d/%d after %s: %s",
                    attempt + 1,
                    self._max_retries,
                    getattr(fn, "__name__", repr(fn)),
                    error,
                )
                time.sleep(delay)
                attempt += 1

    # endregion

    # region Parsing

    @staticmethod
    def _extract_signals(header: object) -> tuple[SignalInfo, ...]:
        """Convert WFDB header signal names and units into SignalInfo tuples.

        Args:
            header: WFDB header object exposing optional `sig_name` and `units`.

        Returns:
            Tuple of normalized SignalInfo entries.
        """
        sig_names = getattr(header, "sig_name", None) or ()
        sig_units = getattr(header, "units", None) or ()
        return tuple(
            SignalInfo(
                code=name.strip().rstrip(",").strip(),
                unit=(unit or "").strip(),
            )
            for name, unit in zip(sig_names, sig_units)
        )

    # endregion


# endregion