"""DATA LAYER (DECLARATIVE BASE)
    Description: Declarative base of the Ingestion-Service tables.
    Responsibility: Collects the metadata of every model, so that the schema can be created in one call.
    Independence: Plain SQLAlchemy base, no dependency on the other modules.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from sqlalchemy.orm import DeclarativeBase

#endregion

#region Declarative Base

class Base(DeclarativeBase):
    """Base class shared by every model of the Ingestion-Service."""

#endregion