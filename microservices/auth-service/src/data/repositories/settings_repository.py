"""DATA ACCESS LAYER (SETTINGS REPOSITORY)
    Description: Implements the Repository pattern for the AppSetting entity of the Auth-Service microservice.
    Responsibility: Handles persistence of runtime settings stored as key/value text through SQLAlchemy, including retrieval, creation, replacement and removal.
    Independence: Encapsulates database access, preventing the business logic layer from depending directly on persistence details.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party
from sqlalchemy.orm import Session

# Data layer
from data.models import AppSetting

#endregion

#region Settings Repository

class SettingsRepository:
    """
        Encapsulates persistence of runtime settings stored as key/value text.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository with a SQLAlchemy session.

            Args:
                session: The database session used for persistence operations.
        """
        self._session = session

    #region Setting Retrieval

    def get(self, key: str) -> str | None:
        """
            Return the stored value of a setting, or ``None`` if it is not set.

            Args:
                key: The name of the setting.
        """
        setting = self._session.get(AppSetting, key)
        return setting.value if setting is not None else None

    #endregion

    #region Setting Update

    def set(self, key: str, value: str) -> None:
        """
            Create or replace a setting.

            Args:
                key: The name of the setting.
                value: The value to store, as text.
        """
        setting = self._session.get(AppSetting, key)
        if setting is None:
            self._session.add(AppSetting(key=key, value=value))
        else:
            setting.value = value
        self._session.commit()

    #endregion

    #region Setting Delete

    def delete(self, key: str) -> None:
        """
            Remove a setting; removing a missing one is not an error.

            Args:
                key: The name of the setting.
        """
        setting = self._session.get(AppSetting, key)
        if setting is not None:
            self._session.delete(setting)
            self._session.commit()

    #endregion

#endregion