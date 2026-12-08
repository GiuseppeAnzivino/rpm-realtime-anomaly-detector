"""DATA ACCESS LAYER (APPLICATION SETTING ORM MODEL)
    Description: Defines the SQLAlchemy ORM model for runtime settings changed by administrators.
    Responsibility: Maps key/value settings (e.g. the retention period of revoked accounts) to the app_settings table.
    Independence: Provides the structural representation of a setting; value conversion is left to the business layer.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party ORM and column types
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

# Internal application import
from data.models.base import Base

#endregion

#region Application Setting ORM Model

class AppSetting(Base):
    """
    ORM model for a runtime setting changed by administrators (key/value).

    Values are stored as text and converted by the business layer.
    """

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(255), nullable=False)

#endregion