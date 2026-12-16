"""BUSINESS LAYER (RECORD SERVICE)
    Description: Coordinates catalog record lookups for UI selection and on-demand background seeding.
    Responsibility: Exposes record listing/retrieval and non-blocking seed execution with progress tracking.
    Independence: Depends only on DatasetCatalog protocol, domain models, and a seed callable.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import asdict, dataclass
from threading import Lock, Thread
from typing import Callable

# Business layer
from business.models.dataset import DatasetRecord
from business.services import DatasetCatalog

# endregion

# region Data Types

# Called as seed_fn(on_progress=<callable>) and returns the number of seeded records
SeedCallback = Callable[..., int]


@dataclass(frozen=True)
class SeedProgress:
    """Snapshot of the background catalog seeding job."""

    status: str = "idle"  # "idle" | "running" | "completed" | "error"
    current_source: str | None = None
    processed: int = 0
    total: int = 0
    seeded_count: int = 0
    skipped_count: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


# endregion

# region Service


class RecordService:
    """Service for listing/reading dataset records and running catalog seeding on demand."""

    def __init__(
        self,
        catalog: DatasetCatalog,
        seed_fn: SeedCallback | None = None,
    ) -> None:
        self._catalog = catalog
        self._seed_fn = seed_fn
        self._lock = Lock()
        self._progress = SeedProgress()

    def list_records(self) -> tuple[DatasetRecord, ...]:
        """Return available dataset records for UI dropdowns or selection lists."""
        return self._catalog.list_records()

    def get_record(self, record: str) -> DatasetRecord:
        """Return metadata for a single record identifier."""
        return self._catalog.get_record(record)

    def get_seed_status(self) -> SeedProgress:
        """Return the current or last seed run snapshot (immutable, so safe to share)."""
        with self._lock:
            return self._progress

    def start_seed(self) -> SeedProgress:
        """Start background catalog seeding if not already running.

        Returns:
            The current SeedProgress snapshot.
        """
        with self._lock:
            if self._seed_fn is None:
                self._progress = SeedProgress(
                    status="error",
                    error="Seed operation is not configured.",
                )
                return self._progress

            # The status is the source of truth: it flips to "completed" or "error"
            # under this same lock, so there is no window where a finished run
            # still looks alive
            if self._progress.status == "running":
                return self._progress

            self._progress = SeedProgress(status="running")
            Thread(
                target=self._run_seed,
                name="record-catalog-seed",
                daemon=True,
            ).start()
            return self._progress

    def _update_progress(
        self,
        *,
        current_source: str | None = None,
        processed: int | None = None,
        total: int | None = None,
        seeded_count: int | None = None,
        skipped_count: int | None = None,
    ) -> None:
        with self._lock:
            self._progress = SeedProgress(
                status="running",
                current_source=(
                    current_source if current_source is not None else self._progress.current_source
                ),
                processed=processed if processed is not None else self._progress.processed,
                total=total if total is not None else self._progress.total,
                seeded_count=(
                    seeded_count if seeded_count is not None else self._progress.seeded_count
                ),
                skipped_count=(
                    skipped_count if skipped_count is not None else self._progress.skipped_count
                ),
                error=None,
            )

    def _run_seed(self) -> None:
        assert self._seed_fn is not None

        def on_progress(**kwargs: object) -> None:
            self._update_progress(
                current_source=kwargs.get("current_source") if isinstance(kwargs.get("current_source"), str) else None,
                processed=kwargs.get("processed") if isinstance(kwargs.get("processed"), int) else None,
                total=kwargs.get("total") if isinstance(kwargs.get("total"), int) else None,
                seeded_count=kwargs.get("seeded_count") if isinstance(kwargs.get("seeded_count"), int) else None,
                skipped_count=kwargs.get("skipped_count") if isinstance(kwargs.get("skipped_count"), int) else None,
            )

        try:
            count = self._seed_fn(on_progress=on_progress)

            with self._lock:
                final_seeded = count if isinstance(count, int) else self._progress.seeded_count
                final_total = max(self._progress.total, self._progress.processed)
                self._progress = SeedProgress(
                    status="completed",
                    current_source=None,
                    processed=final_total,
                    total=final_total,
                    seeded_count=final_seeded,
                    skipped_count=self._progress.skipped_count,
                    error=None,
                )
        except Exception as exc:  # pragma: no cover - defensive error capture for UI status
            with self._lock:
                self._progress = SeedProgress(
                    status="error",
                    current_source=self._progress.current_source,
                    processed=self._progress.processed,
                    total=self._progress.total,
                    seeded_count=self._progress.seeded_count,
                    skipped_count=self._progress.skipped_count,
                    error=str(exc),
                )


# endregion