"""
DATA ACCESS LAYER (REPOSITORIES)
Description: Implements the Repository pattern for the persistent entities of the Auth-Service microservice: user accounts, refresh tokens and runtime settings.
Responsibility: Handles persistence operations on User, RefreshToken and AppSetting entities through SQLAlchemy, including creation, retrieval, updates, deletion, revocation and purge of revoked accounts.
Independence: Encapsulates database access and translates data integrity violations into application-level exceptions, preventing the business logic layer from depending directly on persistence details.
"""

import uuid
from datetime import datetime
from typing import cast

from sqlalchemy import CursorResult, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from business.exceptions import DuplicateEmailError, UserNotFoundError
from data.models import AppSetting, RefreshToken, User, UserRole


#region Email Normalization

def normalise_email(email: str) -> str:
    """
        Return the canonical form of an email address by trimming whitespace
        and converting all characters to lowercase.

        This ensures that addresses differing only in capitalization or
        surrounding whitespace are treated as the same account.

        Args:
            email: The email address to normalize.

        Returns:
            The normalized email address.
    """
    return email.strip().lower()


#endregion


#region User Repository

class UserRepository:
    """
        Encapsulates persistence operations for User accounts.

        The repository operates on a SQLAlchemy session provided by the caller
        and commits each write operation individually. Failed transactions are
        rolled back to restore the session to a usable state.

        Operations requiring an existing user raise ``UserNotFoundError``
        when the specified identifier does not match any record.
    """

    def __init__(self, session: Session) -> None:
        """
            Initialize the repository with a SQLAlchemy session.

            Args:
                session: The database session used for persistence operations.
        """
        self._session = session

    #region User Creation and Deletion

    def add(self, user: User) -> User:
        """
            Persist a new user account and return it with generated fields populated.

            The email address is normalized before insertion. The session is
            committed and the entity refreshed to retrieve database-generated
            or default values.

            Args:
                user: The user entity to persist.

            Returns:
                The persisted user with its generated fields populated.

            Raises:
                DuplicateEmailError: If the email is already registered.
                IntegrityError: If another database constraint is violated.
        """
        user.email = normalise_email(user.email)
        self._session.add(user)
        self._commit(email=user.email)
        self._session.refresh(user)
        return user

    def remove(self, user_id: uuid.UUID) -> None:
        """
            Permanently delete an existing user account.

            Args:
                user_id: The unique identifier of the user to delete.

            Raises:
                UserNotFoundError: If the user does not exist.
                IntegrityError: If a database constraint prevents deletion.
        """
        user = self._require(user_id)
        self._session.delete(user)
        self._session.commit()

    def purge_revoked_clinicians(self, cutoff: datetime) -> int:
        """
            Permanently delete revoked clinicians whose revocation is older than ``cutoff``.

            Only disabled clinician accounts with a revocation time are eligible:
            admins and active accounts are never touched. Their refresh tokens are
            deleted explicitly, so the result does not depend on the database
            enforcing foreign-key cascades.

            Args:
                cutoff: Accounts revoked before this instant are deleted.

            Returns:
                The number of deleted accounts.
        """
        ids = list(
            self._session.scalars(
                select(User.user_id).where(
                    User.role == UserRole.CLINICIAN,
                    User.is_active.is_(False),
                    User.revoked_at.is_not(None),
                    User.revoked_at < cutoff,
                )
            )
        )
        if not ids:
            return 0
        self._session.execute(delete(RefreshToken).where(RefreshToken.user_id.in_(ids)))
        self._session.execute(delete(User).where(User.user_id.in_(ids)))
        self._session.commit()
        return len(ids)

    #endregion

    #region User Retrieval

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """
            Retrieve a user by its primary key.

            Args:
                user_id: The unique identifier of the user.

            Returns:
                The matching user, or ``None`` if no user exists.
        """
        return self._session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """
            Retrieve a user by email address.

            The lookup is case-insensitive and ignores surrounding whitespace
            by normalizing the input before querying the database.

            Args:
                email: The email address used to identify the user.

            Returns:
                The matching user, or ``None`` if no user exists.
        """
        statement = select(User).where(User.email == normalise_email(email))
        return self._session.scalar(statement)

    def list_by_role(self, role: UserRole) -> list[User]:
        """
            Retrieve all users with the given role, ordered by full name.

            Args:
                role: The role to filter by.

            Returns:
                The matching users (possibly empty).
        """
        statement = select(User).where(User.role == role).order_by(User.full_name)
        return list(self._session.scalars(statement))

    #endregion

    #region User Updates

    def set_email(self, user_id: uuid.UUID, email: str) -> User:
        """
            Change the email address of an existing user.

            The new address is normalized before assignment and persistence.

            Args:
                user_id: The unique identifier of the user to update.
                email: The new email address.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
                DuplicateEmailError: If another user already has that email.
                IntegrityError: If another database constraint is violated.
        """
        user = self._require(user_id)
        new_email = normalise_email(email)
        user.email = new_email
        self._commit(email=new_email)
        return user

    def set_full_name(self, user_id: uuid.UUID, full_name: str) -> User:
        """
            Update the full name of an existing user.

            Args:
                user_id: The unique identifier of the user to update.
                full_name: The new full name.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
                IntegrityError: If a database constraint is violated.
        """
        return self._set_attribute(user_id, "full_name", full_name)

    def set_role(self, user_id: uuid.UUID, role: UserRole) -> User:
        """
            Update the application role assigned to an existing user.

            Args:
                user_id: The unique identifier of the user to update.
                role: The new user role.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
                IntegrityError: If a database constraint is violated.
        """
        return self._set_attribute(user_id, "role", role)

    def set_active(self, user_id: uuid.UUID, is_active: bool) -> User:
        """
            Enable or disable an existing user account without deleting it.

            Args:
                user_id: The unique identifier of the user to update.
                is_active: Whether the account should be active.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
                IntegrityError: If a database constraint is violated.
        """
        return self._set_attribute(user_id, "is_active", is_active)

    def set_revoked(self, user_id: uuid.UUID, revoked_at: datetime) -> User:
        """
            Disable an account and record when it was revoked, in one commit.

            Args:
                user_id: The unique identifier of the user to revoke.
                revoked_at: The revocation time to store.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
        """
        user = self._require(user_id)
        user.is_active = False
        user.revoked_at = revoked_at
        self._commit()
        return user

    def set_password_hash(self, user_id: uuid.UUID, password_hash: str) -> User:
        """
            Replace the stored password hash of an existing user.

            The supplied value must already be hashed. Password hashing is
            performed by the business logic layer, not by the repository.

            Args:
                user_id: The unique identifier of the user to update.
                password_hash: The precomputed password hash to store.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
                IntegrityError: If a database constraint is violated.
        """
        return self._set_attribute(user_id, "password_hash", password_hash)

    #endregion

    #region Internal Repository Helpers

    def _require(self, user_id: uuid.UUID) -> User:
        """
            Retrieve an existing user or raise ``UserNotFoundError``.

            Centralizes the existence check used by repository operations
            that require a valid user record.

            Args:
                user_id: The unique identifier of the user to retrieve.

            Returns:
                The matching user.

            Raises:
                UserNotFoundError: If no user exists with the given identifier.
        """
        user = self.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(f"No user with id {user_id}")
        return user

    def _set_attribute(self, user_id: uuid.UUID, name: str, value: object) -> User:
        """
            Update a single user attribute and persist the change.

            Provides a shared implementation for simple field updates,
            avoiding duplicated retrieval, assignment, and commit operations.

            Args:
                user_id: The unique identifier of the user to update.
                name: The name of the attribute to modify.
                value: The new value to assign to the attribute.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If the user does not exist.
                IntegrityError: If a database constraint is violated.
        """
        user = self._require(user_id)
        setattr(user, name, value)
        self._commit()
        return user

    def _commit(self, email: str | None = None) -> None:
        """
            Commit the current transaction and translate duplicate email violations.

            On an integrity error, the transaction is rolled back before
            checking whether the email is already associated with another user.
            If a duplicate is identified, the database exception is translated
            into the corresponding application-level exception.

            Args:
                email: The email address involved in the write operation, if any.
                    Used to distinguish duplicate email violations from other
                    database integrity errors.

            Raises:
                DuplicateEmailError: If the email already belongs to another user.
                IntegrityError: If another database constraint is violated.
        """
        try:
            self._session.commit()
        except IntegrityError as error:
            self._session.rollback()
            if email is not None and self.get_by_email(email) is not None:
                raise DuplicateEmailError(
                    "A user with this email already exists"
                ) from error
            raise

    #endregion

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

    #region Creation and Retrieval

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

    #region Revocation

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

    def get(self, key: str) -> str | None:
        """
            Return the stored value of a setting, or ``None`` if it is not set.

            Args:
                key: The name of the setting.
        """
        setting = self._session.get(AppSetting, key)
        return setting.value if setting is not None else None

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