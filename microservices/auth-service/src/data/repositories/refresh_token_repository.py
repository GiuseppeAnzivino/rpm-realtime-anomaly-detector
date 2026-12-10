"""DATA ACCESS LAYER (REFRESH TOKEN REPOSITORY)
    Description: Implements the Repository pattern for the RefreshToken entity of the Auth-Service microservice.
    Responsibility: Handles persistence operations on refresh tokens through SQLAlchemy, including creation, retrieval by hash and revocation of single tokens or of all the tokens of a user.
    Independence: Encapsulates database access and never handles plaintext tokens, only their SHA-256 hash, preventing the business logic layer from depending directly on persistence details.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import datetime
from typing import cast

# Third-party
from sqlalchemy import CursorResult, select, delete
from sqlalchemy.orm import Session

# Data layer
from data.models import RefreshToken

#endregion

#region Refresh Token Repository

class RefreshTokenRepository:
    """
        Encapsulates persistence operations for RefreshToken records.

        The repository operates on a SQLAlchemy session provided by the caller
        and commits each write operation individually. It never sees the
        plaintext token, only its SHA-256 hash.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository with a SQLAlchemy session.

            Args:
                session: The database session used for persistence operations.
        """
        self._session = session

    #region Token Creation

    def add(self, token: RefreshToken) -> RefreshToken:
        """
            Persist a new refresh token and return it with generated fields populated.

            Args:
                token: The refresh token entity to persist.

            Returns:
                The persisted token with its generated fields populated.

            Raises:
                IntegrityError: If a database constraint is violated.
        """
        self._session.add(token)
        self._session.commit()
        self._session.refresh(token)
        return token

    #endregion

    #region Token Retrieval

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """
            Retrieve a refresh token by the SHA-256 hash of its value.

            Args:
                token_hash: The hexadecimal SHA-256 hash of the token.

            Returns:
                The matching token, or ``None`` if no token exists.
        """
        statement = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self._session.scalar(statement)

    #endregion

    #region Token Deletion

    def delete_by_hash(self, token_hash: str) -> bool:
        """
            Delete a refresh token by the SHA-256 hash of its value.

            The operation is a single DELETE, so it is atomic: if two requests
            delete the same token concurrently, only one of them gets ``True``.
            Deleting an unknown token is not an error and leaves the stored
            data untouched.

            Args:
                token_hash: The hexadecimal SHA-256 hash of the token.

            Returns:
                ``True`` if this call deleted the token, ``False`` if the token
                does not exist.
        """
        statement = delete(RefreshToken).where(RefreshToken.token_hash == token_hash)
        result = cast(CursorResult, self._session.execute(statement))
        self._session.commit()
        return result.rowcount == 1

    def delete_all_for_user(self, user_id: uuid.UUID) -> int:
        """
            Delete every refresh token of a user.

            Args:
                user_id: The unique identifier of the user.

            Returns:
                The number of tokens deleted.
        """
        statement = delete(RefreshToken).where(RefreshToken.user_id == user_id)
        result = cast(CursorResult, self._session.execute(statement))
        self._session.commit()
        return result.rowcount

    def delete_expired_for_user(self, user_id: uuid.UUID, now: datetime) -> int:
        """
            Delete the expired refresh tokens of a user.

            Called at login so that the table does not accumulate tokens that
            were never presented again.

            Args:
                user_id: The unique identifier of the user.
                now: The current time; tokens expiring at or before it are deleted.

            Returns:
                The number of tokens deleted.
        """
        statement = (
            delete(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.expires_at <= now,
            )
            .execution_options(synchronize_session="fetch")
        )
        result = cast(CursorResult, self._session.execute(statement))
        self._session.commit()
        return result.rowcount

    #endregion

#endregion
