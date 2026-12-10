"""Record of the users whose account was revoked, kept in memory."""
import time
from collections.abc import Callable


class RevokedUsers:
    """
    Remembers a revoked user until every access token issued to them has expired.

    The record lives only in memory: after that time the tokens are no longer
    valid, and a gateway restart is covered by the token expiry itself.
    """

    def __init__(
        self,
        ttl_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """
        Args:
            ttl_seconds: How long a revocation is remembered; it must not be
                shorter than the lifetime of an access token.
            clock: A function returning the current time in seconds (injectable for tests).
        """
        self._ttl = ttl_seconds
        self._clock = clock
        self._until: dict[str, float] = {}

    def add(self, user_id: str) -> None:
        """Record a revocation and drop the entries that are no longer needed."""
        now = self._clock()
        self._until = {uid: until for uid, until in self._until.items() if until > now}
        self._until[user_id] = now + self._ttl

    def is_revoked(self, user_id: str) -> bool:
        """Return True while the revocation of the user is still within the token lifetime."""
        until = self._until.get(user_id)
        return until is not None and until > self._clock()