"""DATA LAYER (PATIENT MODEL)
    Description: Simulated patient registered for the ingestion.
    Responsibility: Maps the patients table: identity, dataset source, ingestion state and playback parameters.
    Independence: Depends only on the declarative base and on the ingestion state enum.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

# Third party
from sqlalchemy import BigInteger, Boolean, DateTime, Enum, Float, Index, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

# Shared utilities
from time_utils import utc_now

# Data layer
from data.enums import IngestionState
from data.models.base import Base

if TYPE_CHECKING:
    from data.models.patient_assignment import PatientAssignment
    from data.models.patient_signal import PatientSignal

#endregion

#region Patient


class Patient(Base):
    """
        Simulated patient.

        It is created IDLE with the dataset record and the signals to
        reproduce. Sample rate, playback speed and batch size stay empty
        until the ingestion is started. The label is unique ignoring case.
    """

    __tablename__ = "patients"

    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(100))
    dataset_source: Mapped[str] = mapped_column(String(50))
    source_record: Mapped[str] = mapped_column(String(50))
    ingestion_state: Mapped[IngestionState] = mapped_column(
        Enum(
            IngestionState,
            native_enum=False,
            values_callable=lambda states: [state.value for state in states],
        ),
        default=IngestionState.IDLE,
    )
    position: Mapped[int] = mapped_column(BigInteger, default=0)
    sample_rate_hz: Mapped[float | None] = mapped_column(Float)
    playback_speed: Mapped[float | None] = mapped_column(Float)
    batch_size: Mapped[int | None] = mapped_column(Integer)
    loop_enabled: Mapped[bool | None] = mapped_column(Boolean)
    last_error: Mapped[str | None] = mapped_column(String(255))
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    signals: Mapped[list[PatientSignal]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="PatientSignal.channel_code",
    )
    assignments: Mapped[list[PatientAssignment]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        state = self.ingestion_state.value if self.ingestion_state is not None else None
        return (
            f"Patient(patient_id={self.patient_id!r}, label={self.label!r}, "
            f"ingestion_state={state!r})"
        )


# Labels are unique ignoring case: "Mario" and "mario" cannot both exist.
Index("uq_patients_label_lower", func.lower(Patient.__table__.c.label), unique=True)

#endregion