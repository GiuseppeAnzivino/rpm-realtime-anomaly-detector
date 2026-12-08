"""BUSINESS LAYER (RETENTION SERVICE)
    Description: Retention period and purge of revoked accounts of the Auth-Service microservice.
    Responsibility: Manages the retention period of revoked accounts stored as a runtime setting and purges the clinicians whose retention period has expired.
    Independence: Uses only the repositories; it knows nothing about HTTP.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from collections.abc import Callable
from datetime import datetime, timedelta

# Business layer
from business.time_utils import utc_now

# Data layer
from data.repositories import SettingsRepository, UserRepository

#endregion

# Name of the runtime setting holding the retention period of revoked accounts.
# The setting is absent when the purge is disabled.
RETENTION_SETTING_KEY = "revoked_retention_days"

#region Retention Service

class RetentionService:
    """
        Implements the retention period and purge use cases.

        The clock is injectable so that tests control the purge time.
    """

    def __init__(
        self,
        users: UserRepository,
        settings: SettingsRepository,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        """
            Initialize the service.

            Args:
                users: The repository used to purge the revoked accounts.
                settings: The repository holding the retention period.
                clock: A function returning the current UTC time.
        """
        self._users = users
        self._settings = settings
        self._clock = clock

    #region Gettter & Setter

    def get_retention_days(self) -> int | None:
        """
            Return how many days revoked accounts are kept before being purged.

            A missing setting, or a stored value that is not a valid number of
            days, means the purge is disabled: a corrupted value must never
            cause accounts to be deleted.

            Returns:
                The retention period in days, or ``None`` if the purge is disabled.
        """
        stored = self._settings.get(RETENTION_SETTING_KEY)
        if stored is None:
            return None
        try:
            days = int(stored)
        except ValueError:
            return None
        return days if days >= 1 else None

    def set_retention_days(self, days: int | None) -> int | None:
        """
            Set the retention period of revoked accounts, or disable the purge.

            Args:
                days: The number of days to keep revoked accounts (at least 1),
                    or ``None`` to disable the purge.

            Returns:
                The retention period now in effect (``None`` if disabled).

            Raises:
                ValueError: If ``days`` is lower than 1.
        """
        if days is None:
            self._settings.delete(RETENTION_SETTING_KEY)
            return None
        if days < 1:
            raise ValueError("The retention period must be at least 1 day")
        self._settings.set(RETENTION_SETTING_KEY, str(days))
        return days

    #endregion

    #region Purge

    def purge(self) -> int:
        """
            Delete the revoked clinicians whose retention period has expired.

            Does nothing when the purge is disabled. Only clinicians revoked
            more than the retention period ago are deleted, together with their
            refresh tokens; administrators and active accounts are never touched.

            Returns:
                The number of deleted accounts.
        """
        days = self.get_retention_days()
        if days is None:
            return 0
        return self._users.purge_revoked_clinicians(self._clock() - timedelta(days=days))

    #endregion

#endregion