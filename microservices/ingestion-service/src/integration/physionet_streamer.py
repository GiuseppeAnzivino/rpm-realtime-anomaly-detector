"""INTEGRATION LAYER (PHYSIONET STREAMER)
    Description: Remote PhysioNet WFDB signal fetcher for replay ingestion.
    Responsibility: Fetches raw physiological signal arrays and sampling metadata without DB persistence.
    Independence: Depends on numpy, wfdb, integration models, and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import logging
import random
import time

# Third party
import numpy as np
import wfdb

# Integration models
from integration.models.stream_payload import FetchedSignalPayload

# Application exceptions
from exceptions import (
    DatasetRecordNotFoundError,
    InvalidSignalSelectionError,
    UpstreamFetchError,
    UpstreamRateLimitError,
)

# endregion

logger = logging.getLogger(__name__)

_WFDB_READ_EXCEPTIONS = (OSError, ValueError, RuntimeError)
DEFAULT_MAX_RETRIES = 2
DEFAULT_RETRY_BASE_DELAY_S = 0.5

# region Streamer


class PhysioNetStreamer:
    """Fetches WFDB signal samples for a single record or slice with retry and error mapping."""

    def __init__(
        self,
        *,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_base_delay_s: float = DEFAULT_RETRY_BASE_DELAY_S,
    ) -> None:
        """Initialize the streamer with retry and backoff parameters.

        Args:
            max_retries: Maximum number of retry attempts on transient WFDB/network errors.
            retry_base_delay_s: Base delay in seconds for exponential backoff.

        Raises:
            ValueError: If `max_retries` is negative or `retry_base_delay_s` is negative.
        """
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        if retry_base_delay_s < 0:
            raise ValueError("retry_base_delay_s must be >= 0")

        self._max_retries = max_retries
        self._retry_base_delay_s = retry_base_delay_s

    def fetch_signals(
        self,
        record_id: str,
        pn_dir: str,
        *,
        channels: tuple[str, ...] | None = None,
        sampfrom: int = 0,
        sampto: int | None = None,
    ) -> FetchedSignalPayload:
        """Fetch WFDB signal arrays and sampling metadata for replay.

        Args:
            record_id: PhysioNet record identifier.
            pn_dir: PhysioNet directory/dataset path.
            channels: Optional tuple of channel names to keep.
            sampfrom: Starting sample index (inclusive).
            sampto: Ending sample index (exclusive) or None until end of record.

        Returns:
            FetchedSignalPayload with float32 array of shape (samples, channels).

        Raises:
            ValueError: If identifiers are blank or sample bounds are invalid.
            InvalidSignalSelectionError: If a requested channel is not present in the record.
            DatasetRecordNotFoundError: If the record cannot be found in PhysioNet.
            UpstreamRateLimitError: If PhysioNet throttles the request.
            UpstreamFetchError: If fetching or parsing the signal fails after retries.
        """
        normalized_record = record_id.strip()
        normalized_dir = pn_dir.strip()
        if not normalized_record:
            raise ValueError("record_id must be a non-empty string")
        if not normalized_dir:
            raise ValueError("pn_dir must be a non-empty string")
        if sampfrom < 0:
            raise ValueError("sampfrom must be >= 0")
        if sampto is not None and sampto <= sampfrom:
            raise ValueError("sampto must be greater than sampfrom")

        try:
            signals, fields = self._call_with_retry(
                wfdb.rdsamp,
                normalized_record,
                pn_dir=normalized_dir,
                sampfrom=sampfrom,
                sampto=sampto,
            )
        except _WFDB_READ_EXCEPTIONS as error:
            raise self._map_fetch_error(normalized_record, normalized_dir, error) from error

        raw_names = tuple(
            str(name).strip().rstrip(",").strip()
            for name in (fields.get("sig_name") or ())
        )
        array = np.asarray(signals, dtype=np.float32)
        if array.ndim == 1:
            array = array[:, np.newaxis]

        selected_array, selected_names = self._select_channels(
            record_id=normalized_record,
            array=array,
            names=raw_names,
            requested=channels,
        )

        fs = float(fields.get("fs") or 0.0)
        return FetchedSignalPayload(
            record_id=normalized_record,
            pn_dir=normalized_dir,
            sample_rate_hz=fs,
            channel_names=selected_names,
            signals=selected_array,
        )

    # region Helpers

    @staticmethod
    def _select_channels(
        *,
        record_id: str,
        array: np.ndarray,
        names: tuple[str, ...],
        requested: tuple[str, ...] | None,
    ) -> tuple[np.ndarray, tuple[str, ...]]:
        """Filter and reorder signal columns to match the requested channel names.

        Args:
            record_id: PhysioNet record identifier used for error context.
            array: 2D signal array of shape (samples, channels).
            names: Normalized channel names extracted from the WFDB header.
            requested: Optional tuple of requested channel names; if None or empty, keeps all.

        Returns:
            Tuple containing the sliced signal array and the resolved channel names.

        Raises:
            InvalidSignalSelectionError: If any requested channel is missing from `names`.
        """
        if not requested:
            return array, names

        index_by_name = {name.lower(): idx for idx, name in enumerate(names)}
        indices: list[int] = []
        resolved_names: list[str] = []

        for req in requested:
            key = req.strip().lower()
            if key not in index_by_name:
                raise InvalidSignalSelectionError(
                    f"Signal '{req}' not available in record {record_id}"
                )
            idx = index_by_name[key]
            indices.append(idx)
            resolved_names.append(names[idx])

        return array[:, indices], tuple(resolved_names)

    @staticmethod
    def _map_fetch_error(record_id: str, pn_dir: str, error: Exception) -> Exception:
        """Map a raw WFDB/network exception to an application ingestion or dataset error.

        Args:
            record_id: PhysioNet record identifier being fetched.
            pn_dir: PhysioNet directory/dataset path.
            error: Original exception raised during `wfdb.rdsamp`.

        Returns:
            Domain exception instance matching the failure classification.
        """
        msg = str(error).lower()
        if "429" in msg or "rate limit" in msg or "too many requests" in msg:
            return UpstreamRateLimitError(
                f"Rate limited while fetching record {record_id} from {pn_dir}"
            )
        if "not found" in msg or "404" in msg:
            return DatasetRecordNotFoundError(
                f"Record {record_id} not found in {pn_dir}"
            )
        return UpstreamFetchError(
            f"Failed to fetch signals for record {record_id} from {pn_dir}"
        )

    @staticmethod
    def _is_retryable_error(error: Exception) -> bool:
        """Determine whether a WFDB or transport error warrants a retry attempt.

        Args:
            error: Exception raised by a WFDB callable.

        Returns:
            True if the failure appears transient (network, timeout, HTTP 429/5xx), False otherwise.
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


# endregion