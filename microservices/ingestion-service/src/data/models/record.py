"""DATA LAYER (DATASET CATALOG MODEL)
    Description: Metadata of a PhysioNet record available in the catalog.
    Responsibility: Maps the dataset_catalog_records table, one row per dataset and record.
    Independence: Depends only on the declarative base.
"""

from __future__ import annotations

#region Import

# Standard library
from datetime import datetime

# Third party
from sqlalchemy import DateTime, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

# Shared utilities
from time_utils import utc_now

# Data layer
from data.models.base import Base

#endregion

#region Dataset Catalog Record

class DatasetCatalogRecord(Base):
    """
        Metadata of a PhysioNet record discovered for patient creation.

        Avoids calling wfdb headers on the fly during HTTP requests.
    """

    __tablename__ = "dataset_catalog_records"
    __table_args__ = (
        UniqueConstraint("dataset_code", "record_id", name="uq_catalog_dataset_record"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    dataset_name: Mapped[str] = mapped_column(String(120), nullable=False)
    record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sample_rate_hz: Mapped[int] = mapped_column(Integer, nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    signals: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

#endregion