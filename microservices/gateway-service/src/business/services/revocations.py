"""BUSINESS LAYER (REVOCATIONS)
    Description: In-memory tracking of revoked user accounts until their issued access tokens expire.
    Responsibility: Stores revocation deadlines per user identifier and reports whether a user is currently revoked.
    Independence: Depends only on standard library time and typing utilities, never on transport layers or other microservices code.
"""

from __future__ import annotations

#region Import

# Standard library
import time
from collections.abc import Callable

#endregion

#region Revocation Registry

class RevokedUsers:
    """
    Remembers a revoked user until every access token issued to them has expired.

    The record lives only in memory: after that time the tokens are no longer
    valid, and a gateway restart is covered by the token expiry itself.
    """

    #region Initialization and Mutation

    def __init__(
        self,
        ttl_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Initialize the in-memory revocation registry with a time-to-live and clock source.

        Args:
            ttl_seconds: How long a revocation is remembered; it must not be
                shorter than the lifetime of an access token.
            clock: A function returning the current time in seconds (injectable for tests).

        Returns:
            None.

        Raises:
            None.
        """
        self._ttl = ttl_seconds
        self._clock = clock
        self._until: dict[str, float] = {}

    def add(self, user_id: str) -> None:
        """Record a revocation and drop the entries that are no longer needed.

        Args:
            user_id: Identifier of the revoked user.

        Returns:
            None.

        Raises:
            None.
        """
        now = self._clock()
        self._until = {uid: until for uid, until in self._until.items() if until > now}
        self._until[user_id] = now + self._ttl

    #endregion

    #region Revocation Lookup

    def is_revoked(self, user_id: str) -> bool:
        """Return True while the revocation of the user is still within the token lifetime.

        Args:
            user_id: Identifier of the user being checked.

        Returns:
            True if the user has an active revocation deadline in the future, False otherwise.

        Raises:
            None.
        """
        until = self._until.get(user_id)
        return until is not None and until > self._clock()

    #endregion

#endregion