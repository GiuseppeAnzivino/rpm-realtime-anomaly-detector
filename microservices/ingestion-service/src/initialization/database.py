"""INITIALIZATION (DATABASE)
    Description: Database setup of the Ingestion-Service microservice.
    Responsibility: Creates the engine, the tables and the session factory from a database URL.
    Independence: Depends only on SQLAlchemy and on the data models.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Data layer
from data.models import Base

#endregion

#region Session Factory

def create_session_factory(database_url: str) -> sessionmaker[Session]:
    """Create the engine, build the missing tables and return a session factory.

    Args:
        database_url: SQLAlchemy URL of the database.

    Returns:
        A session factory whose objects stay readable after a commit.
    """
    engine = create_engine(database_url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)

#endregion