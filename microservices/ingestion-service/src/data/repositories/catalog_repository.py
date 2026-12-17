"""DATA LAYER (DATASET CATALOG REPOSITORY)
    Description: Persistence and lookup of PhysioNet record metadata in the Ingestion DB.
    Responsibility: Upserts discovered record metadata and reads catalog entries for patient creation.
    Independence: Knows only the catalog model and SQLAlchemy; it knows nothing about HTTP or wfdb.
"""

from __future__ import annotations

#region Import

# Standard library
from datetime import datetime, timezone

# Third party
from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Data layer
from data.models import DatasetCatalogRecord

#endregion

#region Dataset Catalog Repository

class CatalogRepository:
    """
        Reads and writes PhysioNet catalog records stored in the Ingestion DB.

        The session is injected, so the caller decides which database is used.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository.

            Args:
                session: The SQLAlchemy session used for every operation.
        """
        self._session = session

    #region Queries

    def list_existing_keys(self) -> list[tuple[str, str]]:
        """
            Return (dataset_code, record_id) pairs already present in the catalog.

            Returns:
                List of existing (dataset_code, record_id) tuples.
        """
        statement = select(
            DatasetCatalogRecord.dataset_code,
            DatasetCatalogRecord.record_id,
        )
        return [(str(ds), str(rec)) for ds, rec in self._session.execute(statement).all()]

    def list_by_dataset(self, dataset_code: str) -> list[DatasetCatalogRecord]:
        """
            List all catalog records for a given dataset ordered by record_id.

            Args:
                dataset_code: Short dataset identifier (e.g. 'mitdb' or 'bidmc').

            Returns:
                Matching catalog records ordered by record_id.
        """
        statement = (
            select(DatasetCatalogRecord)
            .where(DatasetCatalogRecord.dataset_code == dataset_code)
            .order_by(DatasetCatalogRecord.record_id.asc())
        )
        return list(self._session.scalars(statement).all())

    def list_all(self) -> list[DatasetCatalogRecord]:
        """
            List all catalog records ordered by dataset and record identifier.

            Returns:
                All stored catalog records.
        """
        statement = (
            select(DatasetCatalogRecord)
            .order_by(
                DatasetCatalogRecord.dataset_code.asc(),
                DatasetCatalogRecord.record_id.asc(),
            )
        )
        return list(self._session.scalars(statement).all())

    def get_by_dataset_and_record(
        self, dataset_code: str, record_id: str
    ) -> DatasetCatalogRecord | None:
        """
            Fetch a single catalog record by dataset code and record identifier.

            Args:
                dataset_code: Short dataset identifier (e.g. 'mitdb' or 'bidmc').
                record_id: Record identifier within the dataset (e.g. '100', 'bidmc01').

            Returns:
                The matching record if present, otherwise None.
        """
        statement = select(DatasetCatalogRecord).where(
            DatasetCatalogRecord.dataset_code == dataset_code,
            DatasetCatalogRecord.record_id == record_id,
        )
        return self._session.scalar(statement)

    #endregion

    #region Mutations

    def upsert_many(self, rows: list[dict]) -> int:
        """
            Insert new catalog records or update existing ones in a batch.

            Args:
                rows: Dictionaries matching DatasetCatalogRecord columns.

            Returns:
                Number of rows processed.
        """
        if not rows:
            return 0

        now = datetime.now(timezone.utc)
        payload = [
            {
                "dataset_code": row["dataset_code"],
                "dataset_name": row["dataset_name"],
                "record_id": row["record_id"],
                "sample_rate_hz": row["sample_rate_hz"],
                "sample_count": row["sample_count"],
                "signals": row["signals"],
                "discovered_at": row.get("discovered_at", now),
            }
            for row in rows
        ]

        try:
            dialect_name = self._session.bind.dialect.name if self._session.bind else ""
            if dialect_name == "postgresql":
                stmt = pg_insert(DatasetCatalogRecord).values(payload)
                stmt = stmt.on_conflict_do_update(
                    constraint="uq_catalog_dataset_record",
                    set_={
                        "dataset_name": stmt.excluded.dataset_name,
                        "sample_rate_hz": stmt.excluded.sample_rate_hz,
                        "sample_count": stmt.excluded.sample_count,
                        "signals": stmt.excluded.signals,
                        "discovered_at": stmt.excluded.discovered_at,
                    },
                )
                self._session.execute(stmt)
            else:
                keys = [(item["dataset_code"], item["record_id"]) for item in payload]
                existing_rows = self._session.scalars(
                    select(DatasetCatalogRecord).where(
                        tuple_(
                            DatasetCatalogRecord.dataset_code,
                            DatasetCatalogRecord.record_id,
                        ).in_(keys)
                    )
                ).all()
                existing_by_key = {
                    (row.dataset_code, row.record_id): row for row in existing_rows
                }

                to_add: list[DatasetCatalogRecord] = []
                for item in payload:
                    key = (item["dataset_code"], item["record_id"])
                    existing = existing_by_key.get(key)
                    if existing is None:
                        to_add.append(DatasetCatalogRecord(**item))
                    else:
                        existing.dataset_name = item["dataset_name"]
                        existing.sample_rate_hz = item["sample_rate_hz"]
                        existing.sample_count = item["sample_count"]
                        existing.signals = item["signals"]
                        existing.discovered_at = item["discovered_at"]

                if to_add:
                    self._session.add_all(to_add)

            self._session.flush()
        except IntegrityError:
            self._session.rollback()
            raise

        return len(payload)

    #endregion

#endregion