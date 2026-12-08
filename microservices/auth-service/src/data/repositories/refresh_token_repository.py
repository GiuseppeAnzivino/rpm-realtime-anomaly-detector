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
from sqlalchemy import CursorResult, select, update, delete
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

    #region Token Revocation

    def revoke(self, token_hash: str, revoked_at: datetime) -> bool:
        """
            Revoke a refresh token that is not yet revoked.

            The operation is a single conditional UPDATE, so it is atomic: if two
            requests revoke the same token concurrently, only one of them gets
            ``True``. Revoking an unknown or already revoked token is not an
            error and leaves the stored data untouched.

            Args:
                token_hash: The hexadecimal SHA-256 hash of the token.
                revoked_at: The revocation time to store.

            Returns:
                ``True`` if this call revoked the token, ``False`` if the token
                does not exist or was already revoked.
        """
        statement = (
            update(RefreshToken)
            .where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        result = cast(CursorResult, self._session.execute(statement))
        self._session.commit()
        return result.rowcount == 1

    def revoke_all_for_user(self, user_id: uuid.UUID, revoked_at: datetime) -> int:
        """
            Revoke every refresh token of a user that is not yet revoked.

            Args:
                user_id: The unique identifier of the user.
                revoked_at: The revocation time to store.

            Returns:
                The number of tokens revoked.
        """
        statement = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        result = cast(CursorResult, self._session.execute(statement))
        self._session.commit()
        return result.rowcount

    #endregion

    #region Token Deletion

    def delete_all_for_user(self, user_id: uuid.UUID) -> int:
        """
            Delete every refresh token of a user, open or revoked.

            Args:
                user_id: The unique identifier of the user.

            Returns:
                The number of tokens deleted.
        """
        statement = delete(RefreshToken).where(RefreshToken.user_id == user_id)
        result = cast(CursorResult, self._session.execute(statement))
        self._session.commit()
        return result.rowcount

    #endregion

#endregion
