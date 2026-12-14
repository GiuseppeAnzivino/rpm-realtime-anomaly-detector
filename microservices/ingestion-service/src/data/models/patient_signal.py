"""DATA LAYER (PATIENT SIGNAL MODEL)
    Description: Signal of a dataset record that a patient reproduces.
    Responsibility: Maps the patient_signals table, one row per patient and channel.
    Independence: Depends only on the declarative base.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from typing import TYPE_CHECKING

# Third party
from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

# Data layer
from data.models.base import Base

if TYPE_CHECKING:
    from data.models.patient import Patient

#endregion

#region Patient Signal

class PatientSignal(Base):
    """
        A channel of the dataset record reproduced by a patient.

        The same channel can be reproduced by many patients, but only once
        by each of them. The rows are deleted together with the patient.
    """

    __tablename__ = "patient_signals"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("patients.patient_id", ondelete="CASCADE"), primary_key=True
    )
    channel_code: Mapped[str] = mapped_column(String(20), primary_key=True)

    patient: Mapped[Patient] = relationship(back_populates="signals")

#endregion