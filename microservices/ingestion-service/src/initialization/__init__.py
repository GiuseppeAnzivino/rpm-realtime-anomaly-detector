"""INITIALIZATION (PACKAGE)
    Description: Startup setup of the Ingestion-Service microservice.
    Responsibility: Re-exports the database initialization.
    Independence: Depends only on SQLAlchemy and on the data models.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Initialization
from initialization.database import create_session_factory

#endregion

__all__ = ["create_session_factory"]