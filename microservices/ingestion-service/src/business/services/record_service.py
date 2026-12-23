"""BUSINESS LAYER (RECORD SERVICE)
    Description: Record catalog lookup use cases and delegation to catalog seeding.
    Responsibility: Lists/retrieves dataset records for UI selection and exposes seed start/status operations.
    Independence: Depends on business models, business DTO mappers, data CatalogRepository, CatalogSeedService, and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from typing import TYPE_CHECKING

# Business layer
from business.dto.catalog_dto import to_domain_record
from business.models import DatasetRecord
from business.services.catalog_seed_service import CatalogSeedService, SeedProgress

# Data layer
from data.repositories import CatalogRepository

# Application exceptions
from exceptions import DatasetRecordNotFoundError

if TYPE_CHECKING:
    from integration.models import DatasetSourceConfig

# endregion

# region Service


class RecordService:
    """Service for listing/reading dataset records and delegating catalog seeding."""

    def __init__(
        self,
        repository: CatalogRepository,
        seed_service: CatalogSeedService | None = None,
    ) -> None:
        """Initialize the record service.

        Args:
            repository: Repository used to query catalog records (bound to the request session).
            seed_service: Optional coordinator handling background or on-demand catalog seeding.
        """
        self._repository = repository
        self._seed_service = seed_service

    # region Getter

    def list_records(self) -> tuple[DatasetRecord, ...]:
        """Return all catalog records stored in the database.

        Returns:
            A tuple of DatasetRecord domain objects.
        """
        return tuple(to_domain_record(row) for row in self._repository.list_all())

    def get_record(self, record: str) -> DatasetRecord:
        """Return metadata for a single record from the database.

        Args:
            record: Identifier of the dataset record to retrieve.

        Returns:
            The matching DatasetRecord domain object.

        Raises:
            DatasetRecordNotFoundError: If no record with the given identifier exists in the catalog.
        """
        row = self._repository.get_by_record_id(record)
        if row is None:
            raise DatasetRecordNotFoundError(f"Record {record} is not in the catalog")
        return to_domain_record(row)

    # endregion

    # region Seeding Delegation

    def start_seed(
        self,
        sources: tuple[DatasetSourceConfig, ...] | None = None,
        *,
        commit: bool = True,
        batch_size: int | None = None,
        max_workers: int | None = None,
    ) -> SeedProgress:
        """Start background catalog seeding if configured and not already running.

        Args:
            sources: Optional dataset sources override; uses default sources when None.
            commit: Whether to commit each batch transaction.
            batch_size: Optional override for the number of records per batch.
            max_workers: Optional maximum number of worker threads for header fetching.

        Returns:
            The current or newly started SeedProgress snapshot.
        """
        if self._seed_service is None:
            return SeedProgress(
                running=False,
                error="Seed operation is not configured.",
            )
        return self._seed_service.start_seed(
            sources=sources,
            commit=commit,
            batch_size=batch_size,
            max_workers=max_workers,
        )

    def get_seed_status(self) -> SeedProgress:
        """Return a thread-safe snapshot of the current catalog seeding progress.

        Returns:
            A copy of the latest SeedProgress snapshot.
        """
        if self._seed_service is None:
            return SeedProgress(running=False, error="Seed operation is not configured.")
        return self._seed_service.get_seed_status()

    # endregion

# endregion