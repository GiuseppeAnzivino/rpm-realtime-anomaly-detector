"""BUSINESS LAYER (CLINICIAN SERVICE)
    Description: Clinician account management of the Auth-Service microservice.
    Responsibility: Creates, lists, updates, revokes and deletes clinician accounts; on revocation it closes the refresh tokens of the account and notifies the registered callback.
    Independence: Uses only the repositories and the password module; it knows nothing about HTTP.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from collections.abc import Callable
from datetime import datetime

# Business layer
from business.security import hash_password
from business.time_utils import utc_now

# Data layer
from data.enums import UserRole
from data.models import User
from data.repositories import RefreshTokenRepository, UserRepository

# Application exceptions
# Application exceptions
from exceptions import AccountNotRevokedError, AccountRevokedError, UserNotFoundError

#endregion

#region Clinician Service

class ClinicianService:
    """
        Implements the clinician account use cases available to administrators.

        Only accounts with the clinician role are reachable: an administrator
        referenced by one of these operations is reported as not found. The
        clock is injectable so that tests control the revocation time.
    """

    def __init__(
        self,
        users: UserRepository,
        refresh_tokens: RefreshTokenRepository,
        clock: Callable[[], datetime] = utc_now,
        on_revoked: Callable[[uuid.UUID], None] | None = None,
    ) -> None:
        """
            Initialize the service.

            Args:
                users: The repository used to store and look up users.
                refresh_tokens: The repository used to revoke refresh tokens.
                clock: A function returning the current UTC time.
                on_revoked: Called with the user id after an account is revoked; None to disable
        """
        self._users = users
        self._refresh_tokens = refresh_tokens
        self._clock = clock
        self._on_revoked = on_revoked

    #region Account Creation

    def create(self, email: str, full_name: str, password: str) -> User:
        """
            Create an active clinician account.

            The password is hashed here; the role is always clinician.

            Args:
                email: The email address of the new account.
                full_name: The full name of the clinician.
                password: The plaintext initial password.

            Returns:
                The persisted user.

            Raises:
                DuplicateEmailError: If the email is already registered.
        """
        return self._users.add(
            User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role=UserRole.CLINICIAN,
            )
        )

    #endregion

    #region Account Listing

    def list_clinicians(self) -> list[User]:
        """
            List all clinician accounts, including revoked ones, ordered by name.

            Returns:
                The clinician accounts (possibly empty).
        """
        return self._users.list_by_role(UserRole.CLINICIAN)

    #endregion

    #region Account Updating

    def update(
        self,
        user_id: uuid.UUID,
        email: str | None = None,
        full_name: str | None = None,
        password: str | None = None,
    ) -> User:
        """
            Change the email, name and/or password of a clinician account.

            Fields left as ``None`` are not touched. The email is changed first,
            so a duplicate email is reported before anything else is modified.
            Role and active status can never be changed here.

            Args:
                user_id: The unique identifier of the clinician.
                email: The new email address, if it must change.
                full_name: The new full name, if it must change.
                password: The new plaintext password, if it must change.

            Returns:
                The updated user.

            Raises:
                UserNotFoundError: If no clinician has this identifier.
                AccountRevokedError: If the account has been revoked.
                DuplicateEmailError: If another user already has the new email.
        """
        user = self._require_clinician(user_id)
        if user.revoked_at is not None:
            raise AccountRevokedError("A revoked account cannot be modified")

        if email is not None:
            self._users.set_email(user.user_id, email)
        if full_name is not None:
            self._users.set_full_name(user.user_id, full_name)
        if password is not None:
            self._users.set_password_hash(user.user_id, hash_password(password))
        return user

    #endregion

    #region Account Revocation

    def revoke(self, user_id: uuid.UUID) -> None:
        """
            Revoke a clinician account.

            The account is disabled with the revocation time recorded, then all
            of its refresh tokens are revoked, so no new access token can be
            issued. The operation is idempotent: revoking an already revoked
            account changes nothing, so the original revocation time (which
            starts the purge period) is kept.

            Args:
                user_id: The unique identifier of the clinician.

            Raises:
                UserNotFoundError: If no clinician has this identifier.
        """
        user = self._require_clinician(user_id)
        if user.revoked_at is not None:
            return

        now = self._clock()
        self._users.set_revoked(user.user_id, now)
        self._refresh_tokens.revoke_all_for_user(user.user_id, now)
        if self._on_revoked is not None:
            self._on_revoked(user.user_id)

    #endregion

    #region Account Deletion

    def delete(self, user_id: uuid.UUID) -> None:
        """
            Permanently delete a revoked clinician account.

            Deletion is a deliberate second step after revocation: an account
            that has not been revoked yet cannot be deleted. The refresh tokens
            of the account are removed together with it.

            Args:
                user_id: The unique identifier of the clinician.

            Raises:
                UserNotFoundError: If no clinician has this identifier.
                AccountNotRevokedError: If the account has not been revoked yet.
        """
        user = self._require_clinician(user_id)
        if user.revoked_at is None:
            raise AccountNotRevokedError("An account must be revoked before it can be deleted")

        self._refresh_tokens.delete_all_for_user(user.user_id)
        self._users.remove(user.user_id)

    #endregion

    #region Internal Helpers

    def _require_clinician(self, user_id: uuid.UUID) -> User:
        """
            Retrieve a clinician or raise ``UserNotFoundError``.

            An account with another role is treated as missing, so the clinician
            operations can never act on an administrator.

            Args:
                user_id: The unique identifier of the clinician.

            Returns:
                The matching clinician.

            Raises:
                UserNotFoundError: If the user is missing or is not a clinician.
        """
        user = self._users.get_by_id(user_id)
        if user is None or user.role is not UserRole.CLINICIAN:
            raise UserNotFoundError(f"No clinician with id {user_id}")
        return user

    #endregion

#endregion