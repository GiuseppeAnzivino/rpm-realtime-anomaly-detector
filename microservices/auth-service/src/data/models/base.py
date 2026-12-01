"""DATA ACCESS LAYER (ORM BASE)
    Description: Declares the SQLAlchemy declarative base shared by all Auth-Service ORM models.
    Responsibility: Provides the common metadata registry used to map model classes to database tables and to create the schema.
    Independence: Contains no entity definitions or persistence logic; it only provides the base class that model modules extend.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Base class for declarative ORM models
from sqlalchemy.orm import DeclarativeBase

#endregion

#region Declarative Base

class Base(DeclarativeBase):
    """
    Base declarative class shared by all Auth-Service ORM models.
    Provides the common SQLAlchemy metadata registry used to manage table mappings.
    """

#endregion