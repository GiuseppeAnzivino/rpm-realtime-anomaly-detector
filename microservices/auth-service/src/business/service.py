"""
BUSINESS LAYER (AUTHENTICATION AND ACCOUNT SERVICE)
Description: Login, refresh and logout logic and clinician account management of the Auth-Service microservice.
Responsibility: Verifies the credentials of a user, issues JWT access tokens together with stored refresh tokens, rotates refresh tokens and revokes them on logout; creates, lists, updates and revokes clinician accounts, manages the retention period of revoked accounts and purges the ones that expired.
Independence: Uses only the repositories, the password module and the token module; it knows nothing about HTTP.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from business.exceptions import (
    AccountRevokedError,
    InvalidCredentialsError,
    InvalidTokenError,
    UserNotFoundError,
)
from business.security import hash_password, needs_rehash, verify_password
from business.tokens import (
    TokenSettings,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from data.models import RefreshToken, User, UserRole
from data.repository import RefreshTokenRepository, SettingsRepository, UserRepository

# Name of the runtime setting holding the retention period of revoked accounts.
# The setting is absent when the purge is disabled.
RETENTION_SETTING_KEY = "revoked_retention_days"

# Verified when the user does not exist, so that "unknown email" and
# "wrong password" take the same time and the response does not reveal
# which emails are registered.
_DUMMY_HASH = hash_password("dummy-password")


def _utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def _ensure_utc(value: datetime) -> datetime:
    """
        Return the datetime as timezone-aware UTC.

        Some databases (e.g. SQLite) return naive datetimes even for
        timezone-aware columns; they are interpreted as UTC, which is how
        they are written.

        Args:
            value: The datetime to normalize.

        Returns:
            The same instant, timezone-aware.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


#region Token Result

@dataclass(frozen=True)
class LoginResult:
    """
        The outcome of a successful login or refresh.

        Attributes:
            access_token: The signed JWT.
            refresh_token: The plaintext refresh token, shown only this once.
            expires_in: Lifetime of the access token, in seconds.
    """

    access_token: str
    refresh_token: str
    expires_in: int

#endregion


#region Authentication Service

class AuthService:
    """
        Implements the login, refresh and logout use cases.

        The clock is injectable so that tests control the issue and expiry times.
    """

    def __init__(
        self,
        users: UserRepository,
        refresh_tokens: RefreshTokenRepository,
        settings: TokenSettings,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """
            Initialize the service.

            Args:
                users: The repository used to look up users.
                refresh_tokens: The repository used to store and revoke refresh tokens.
                settings: The token settings.
                clock: A function returning the current UTC time.
        """
        self._users = users
        self._refresh_tokens = refresh_tokens
        self._settings = settings
        self._clock = clock

    #region Use Cases

    def login(self, email: str, password: str) -> LoginResult:
        """
            Authenticate a user and issue an access token and a refresh token.

            A disabled account is rejected like a wrong password. If the stored
            hash was created with outdated Argon2 parameters, it is upgraded
            after the successful check.

            Args:
                email: The email address of the user.
                password: The plaintext password.

            Returns:
                The access token, the refresh token and the access token lifetime.

            Raises:
                InvalidCredentialsError: If the email or password is wrong or the
                    account is disabled.
        """
        user = self._users.get_by_email(email)
        stored_hash = user.password_hash if user is not None else _DUMMY_HASH
        password_ok = verify_password(password, stored_hash)
        if user is None or not password_ok or not user.is_active:
            raise InvalidCredentialsError("Invalid email or password")

        if needs_rehash(user.password_hash):
            self._users.set_password_hash(user.user_id, hash_password(password))

        return self._issue_tokens(user, self._clock())

    def refresh(self, refresh_token: str) -> LoginResult:
        """
            Exchange a valid refresh token for a new access token and refresh token.

            The presented token is revoked (rotation), so it can be used only once.
            A token of a disabled or deleted user is rejected.

            Args:
                refresh_token: The plaintext refresh token.

            Returns:
                A new access token, a new refresh token and the access token lifetime.

            Raises:
                InvalidTokenError: If the token is unknown, revoked, expired,
                    belongs to a disabled or missing user, or was revoked by a
                    concurrent request.
        """
        now = self._clock()
        token_hash = hash_refresh_token(refresh_token)
        stored = self._refresh_tokens.get_by_hash(token_hash)
        if (
            stored is None
            or stored.revoked_at is not None
            or _ensure_utc(stored.expires_at) <= now
        ):
            raise InvalidTokenError("Invalid refresh token")

        user = self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise InvalidTokenError("Invalid refresh token")

        if not self._refresh_tokens.revoke(token_hash, now):
            raise InvalidTokenError("Invalid refresh token")

        return self._issue_tokens(user, now)

    def logout(self, refresh_token: str) -> None:
        """
            Revoke a refresh token.

            The operation is idempotent: an unknown or already revoked token is
            ignored, so the caller cannot learn whether the token existed.

            Args:
                refresh_token: The plaintext refresh token to revoke.
        """
        self._refresh_tokens.revoke(hash_refresh_token(refresh_token), self._clock())

    #endregion

    #region Internal Helpers

    def _issue_tokens(self, user: User, now: datetime) -> LoginResult:
        """
            Create an access token and store a new refresh token for the user.

            Only the hash of the refresh token is persisted.

            Args:
                user: The authenticated user.
                now: The issue time.

            Returns:
                The access token, the plaintext refresh token and the access
                token lifetime.
        """
        access_token = create_access_token(
            user.user_id, user.role.value, self._settings, now=now
        )
        refresh_token = generate_refresh_token()
        self._refresh_tokens.add(
            RefreshToken(
                user_id=user.user_id,
                token_hash=hash_refresh_token(refresh_token),
                expires_at=now + timedelta(days=self._settings.refresh_token_days),
            )
        )
        return LoginResult(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._settings.access_token_minutes * 60,
        )

    #endregion

#endregion


#region Clinician Service

class ClinicianService:
    """
        Implements the clinician account use cases available to administrators.

        Only accounts with the clinician role are reachable: an administrator
        referenced by one of these operations is reported as not found. The
        clock is injectable so that tests control the revocation and purge times.
    """

    def __init__(
        self,
        users: UserRepository,
        refresh_tokens: RefreshTokenRepository,
        settings: SettingsRepository,
        clock: Callable[[], datetime] = _utc_now,
        on_revoked: Callable[[uuid.UUID], None] | None = None,
    ) -> None:
        """
            Initialize the service.

            Args:
                users: The repository used to store and look up users.
                refresh_tokens: The repository used to revoke refresh tokens.
                settings: The repository holding the retention period.
                clock: A function returning the current UTC time.
                on_revoked: Called with the user id after an account is revoked; None to disable
        """
        self._users = users
        self._refresh_tokens = refresh_tokens
        self._settings = settings
        self._clock = clock
        self._on_revoked = on_revoked

    #region Account Use Cases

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

    def list_clinicians(self) -> list[User]:
        """
            List all clinician accounts, including revoked ones, ordered by name.

            Returns:
                The clinician accounts (possibly empty).
        """
        return self._users.list_by_role(UserRole.CLINICIAN)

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

    #region Retention and Purge Use Cases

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