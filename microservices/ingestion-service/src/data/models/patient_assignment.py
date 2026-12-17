"""DATA LAYER (PATIENT ASSIGNMENT MODEL)
    Description: Assignment linking a simulated patient in Ingestion DB to a clinician in Auth DB.
    Responsibility: Maps the patient_assignments table with composite primary key (patient_id, clinician_id).
    Independence: Depends only on the declarative base, patient primary key, and time utilities.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

# Third party
from sqlalchemy import DateTime, ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

# Shared utilities
from time_utils import utc_now

# Data layer
from data.models.base import Base

if TYPE_CHECKING:
    from data.models.patient import Patient

# endregion

# region PatientAssignment


class PatientAssignment(Base):
    """
        Assignment of a simulated patient to a clinician.

        clinician_id is a logical reference to users in Auth DB without a physical
        foreign key constraint across databases.
    """

    __tablename__ = "patient_assignments"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        primary_key=True,
    )
    clinician_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    patient: Mapped[Patient] = relationship(back_populates="assignments")

    def __repr__(self) -> str:
        return (
            f"PatientAssignment(patient_id={self.patient_id!r}, "
            f"clinician_id={self.clinician_id!r})"
        )


# endregion