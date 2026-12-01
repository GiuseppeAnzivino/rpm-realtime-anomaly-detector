"""
TEST SUITE (AUTHENTICATION AND ACCOUNT SERVICE TESTS)
    Description: Validates the authentication service login, refresh and logout workflows, credential verification, account status checks, refresh token rotation and password hash upgrades, and the clinician account service (creation, listing, update, revocation, retention period and purge).
    Responsibility: Ensures successful authentication produces valid access and refresh tokens, invalid credentials and disabled accounts are rejected, refresh tokens are stored hashed, rotated and revoked correctly, outdated password hashes are upgraded transparently, clinician accounts are created with a hashed password, updated partially, protected when revoked or administrators, revoked together with all their refresh tokens, and purged only after the configured retention period.
    Independence: Isolated service-level tests using an in-memory SQLite database, mocked time, and controlled password hashes to validate authentication and account behavior without external services.
"""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
from argon2 import PasswordHasher
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from business.service import (
    RETENTION_SETTING_KEY,
    AuthService,
    ClinicianService,
    _ensure_utc,
)
from business.exceptions import (
    AccountRevokedError,
    AuthenticationError,
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidTokenError,
    UserNotFoundError,
)
from business.security import hash_password, verify_password
from business.tokens import (
    MIN_SECRET_LENGTH,
    TokenSettings,
    decode_access_token,
    hash_refresh_token,
)
from data.models import Base, RefreshToken, User, UserRole
from data.repository import RefreshTokenRepository, SettingsRepository, UserRepository


#region Test Configuration
NOW = datetime.now(timezone.utc).replace(microsecond=0)
SETTINGS = TokenSettings(jwt_secret="a" * MIN_SECRET_LENGTH)
PASSWORD = "correct-password-1"
NEW_PASSWORD = "another-long-password"

# Generate a valid Argon2 hash with weaker parameters to simulate an outdated hash.
# The reduced parameters ensure that needs_rehash() detects it during authentication.
OUTDATED_HASH = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
#endregion


#region Fixtures
@pytest.fixture(name="session")
def fixture_session():
    """Provide an isolated in-memory database session for each test.

        The database schema is created before the test and the engine is disposed
        after the session is closed to prevent resources from leaking between tests.
    """
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture(name="repository")
def fixture_repository(session):
    """Provide a user repository backed by the test database.

        Args:
            session: SQLAlchemy session fixture used for database operations.
    """
    return UserRepository(session)


@pytest.fixture(name="refresh_repository")
def fixture_refresh_repository(session):
    """Provide a refresh token repository backed by the test database.

        Args:
            session: SQLAlchemy session fixture used for database operations.
    """
    return RefreshTokenRepository(session)


@pytest.fixture(name="settings_repository")
def fixture_settings_repository(session):
    """Provide a settings repository backed by the test database.

        Args:
            session: SQLAlchemy session fixture used for database operations.
    """
    return SettingsRepository(session)


@pytest.fixture(name="user")
def fixture_user(repository):
    """Create a clinician account with a valid password hash for authentication tests.

        Args:
            repository: User repository fixture used to persist the test account.
    """
    return repository.add(
        User(
            email="mario@example.com",
            password_hash=hash_password(PASSWORD),
            full_name="Mario",
            role=UserRole.CLINICIAN,
        )
    )


@pytest.fixture(name="clock")
def fixture_clock():
    """Provide a controllable clock fixed at the reference time.

        Tests can move time forward by changing its return_value.
    """
    return Mock(return_value=NOW)


@pytest.fixture(name="service")
def fixture_service(repository, refresh_repository, clock, user):
    """Provide an authentication service with a deterministic clock.

        Args:
            repository: User repository used by the authentication service.
            refresh_repository: Refresh token repository used by the authentication service.
            clock: Controllable clock injected into the service.
            user: Persisted user fixture required for the service setup.
    """
    return AuthService(repository, refresh_repository, SETTINGS, clock=clock)


@pytest.fixture(name="clinician_service")
def fixture_clinician_service(repository, refresh_repository, settings_repository, clock):
    """Provide a clinician account service with a deterministic clock.

        Args:
            repository: User repository used by the clinician service.
            refresh_repository: Refresh token repository used by the clinician service.
            settings_repository: Settings repository used by the clinician service.
            clock: Controllable clock injected into the service.
    """
    return ClinicianService(repository, refresh_repository, settings_repository, clock=clock)


@pytest.fixture(name="clinician")
def fixture_clinician(clinician_service):
    """Create a clinician account through the clinician service.

        Args:
            clinician_service: Service used to create the account.
    """
    return clinician_service.create("rossi@example.com", "Mario Rossi", PASSWORD)

@pytest.fixture(name="on_revoked")
def fixture_on_revoked():
    """Provide a mock callback that records the revocation notices.

        It stands in for the notifier that announces a revocation to the gateway.
    """
    return Mock()


@pytest.fixture(name="notifying_service")
def fixture_notifying_service(
    repository, refresh_repository, settings_repository, clock, on_revoked
):
    """Provide a clinician account service that announces every revocation.

        Args:
            repository: User repository used by the clinician service.
            refresh_repository: Refresh token repository used by the clinician service.
            settings_repository: Settings repository used by the clinician service.
            clock: Controllable clock injected into the service.
            on_revoked: Callback receiving the identifier of each revoked user.
    """
    return ClinicianService(
        repository,
        refresh_repository,
        settings_repository,
        clock=clock,
        on_revoked=on_revoked,
    )


@pytest.fixture(name="admin")
def fixture_admin(repository):
    """Create an administrator account that clinician operations must never reach.

        Args:
            repository: User repository fixture used to persist the test account.
    """
    return repository.add(
        User(
            email="admin@example.com",
            password_hash="not-a-real-hash",
            full_name="Admin",
            role=UserRole.ADMIN,
        )
    )

#endregion


#region Login Tests
def test_login_success_returns_a_valid_access_token(service, user):
    """Verify that valid credentials produce an access token with the expected claims and lifetime."""
    result = service.login("mario@example.com", PASSWORD)

    claims = decode_access_token(result.access_token, SETTINGS)
    assert claims["sub"] == str(user.user_id)
    assert claims["role"] == "clinician"
    assert claims["iat"] == int(NOW.timestamp())
    assert result.expires_in == 15 * 60
    assert result.refresh_token


def test_login_email_is_normalised(service):
    """Verify that login accepts an email address with surrounding whitespace and mixed case."""
    assert service.login("  Mario@Example.com ", PASSWORD).access_token


def test_login_wrong_password_is_rejected(service):
    """Verify that incorrect passwords are rejected during authentication."""
    with pytest.raises(InvalidCredentialsError):
        service.login("mario@example.com", "wrong-password")


def test_login_unknown_user_is_rejected(service):
    """Verify that login attempts for nonexistent accounts are rejected."""
    with pytest.raises(InvalidCredentialsError):
        service.login("nobody@example.com", PASSWORD)


def test_login_disabled_account_is_rejected(service, repository, user):
    """Verify that inactive accounts cannot authenticate successfully.

        Args:
            service: Authentication service fixture.
            repository: User repository used to update the account status.
            user: Persisted user whose active status is disabled for the test.
    """
    repository.set_active(user.user_id, False)
    with pytest.raises(InvalidCredentialsError):
        service.login("mario@example.com", PASSWORD)


def test_invalid_credentials_is_an_authentication_error(service):
    """Verify that invalid credentials are also classified as authentication errors."""
    with pytest.raises(AuthenticationError):
        service.login("nobody@example.com", PASSWORD)

#endregion


#region Login Refresh Token Tests
def test_login_stores_only_the_hash_of_the_refresh_token(
    service, refresh_repository, user
):
    """Verify that login persists the refresh token hash for the user and never the plaintext token."""
    result = service.login("mario@example.com", PASSWORD)

    stored = refresh_repository.get_by_hash(hash_refresh_token(result.refresh_token))
    assert stored is not None
    assert stored.user_id == user.user_id
    assert stored.token_hash != result.refresh_token
    assert stored.revoked_at is None


def test_login_refresh_token_expires_after_the_configured_days(
    service, refresh_repository
):
    """Verify that the stored refresh token expires after the configured number of days."""
    result = service.login("mario@example.com", PASSWORD)

    stored = refresh_repository.get_by_hash(hash_refresh_token(result.refresh_token))
    assert _ensure_utc(stored.expires_at) == NOW + timedelta(days=SETTINGS.refresh_token_days)


def test_failed_login_does_not_store_a_refresh_token(service, session):
    """Verify that a rejected login does not create any refresh token."""
    with pytest.raises(InvalidCredentialsError):
        service.login("mario@example.com", "wrong-password")

    assert session.query(RefreshToken).count() == 0

#endregion


#region Refresh Tests
def test_refresh_returns_new_tokens_and_revokes_the_old_one(
    service, refresh_repository, user
):
    """Verify that refreshing issues a new token pair and revokes the presented refresh token."""
    first = service.login("mario@example.com", PASSWORD)

    second = service.refresh(first.refresh_token)

    old = refresh_repository.get_by_hash(hash_refresh_token(first.refresh_token))
    new = refresh_repository.get_by_hash(hash_refresh_token(second.refresh_token))
    claims = decode_access_token(second.access_token, SETTINGS)
    assert second.refresh_token != first.refresh_token
    assert second.expires_in == 15 * 60
    assert claims["sub"] == str(user.user_id)
    assert old.revoked_at is not None
    assert new.revoked_at is None


def test_refresh_token_can_be_used_only_once(service):
    """Verify that a refresh token that has already been rotated is rejected."""
    first = service.login("mario@example.com", PASSWORD)
    service.refresh(first.refresh_token)

    with pytest.raises(InvalidTokenError):
        service.refresh(first.refresh_token)


def test_refresh_rejects_an_unknown_token(service):
    """Verify that a refresh token that was never issued is rejected."""
    with pytest.raises(InvalidTokenError):
        service.refresh("unknown-token")


def test_refresh_rejects_an_expired_token(service, clock):
    """Verify that a refresh token is rejected after its expiry time."""
    result = service.login("mario@example.com", PASSWORD)
    clock.return_value = NOW + timedelta(days=SETTINGS.refresh_token_days + 1)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_at_the_exact_expiry_time(service, clock):
    """Verify that a refresh token is already invalid at the exact instant of its expiry."""
    result = service.login("mario@example.com", PASSWORD)
    clock.return_value = NOW + timedelta(days=SETTINGS.refresh_token_days)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_revoked_by_logout(service):
    """Verify that a refresh token revoked by logout cannot be used to refresh."""
    result = service.login("mario@example.com", PASSWORD)
    service.logout(result.refresh_token)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_of_a_disabled_user(service, repository, user):
    """Verify that the refresh token of a disabled account is rejected."""
    result = service.login("mario@example.com", PASSWORD)
    repository.set_active(user.user_id, False)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_of_a_deleted_user(service, repository, user):
    """Verify that the refresh token of a user who no longer exists is rejected."""
    result = service.login("mario@example.com", PASSWORD)
    repository.remove(user.user_id)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_revoked_by_a_concurrent_request(
    repository, clock, user
):
    """Verify that a refresh fails and issues nothing when another request revokes the token first.

        The refresh token repository is mocked so that the atomic revocation reports
        that the token was already revoked after the initial checks passed.
    """
    refresh_tokens = Mock(spec=RefreshTokenRepository)
    refresh_tokens.get_by_hash.return_value = RefreshToken(
        user_id=user.user_id,
        token_hash="a" * 64,
        expires_at=NOW + timedelta(days=1),
    )
    refresh_tokens.revoke.return_value = False
    service = AuthService(repository, refresh_tokens, SETTINGS, clock=clock)

    with pytest.raises(InvalidTokenError):
        service.refresh("some-token")

    refresh_tokens.add.assert_not_called()


def test_invalid_refresh_token_is_an_authentication_error(service):
    """Verify that invalid refresh tokens are also classified as authentication errors."""
    with pytest.raises(AuthenticationError):
        service.refresh("unknown-token")

#endregion


#region Logout Tests
def test_logout_revokes_the_refresh_token(service, refresh_repository):
    """Verify that logout marks the stored refresh token as revoked."""
    result = service.login("mario@example.com", PASSWORD)

    service.logout(result.refresh_token)

    stored = refresh_repository.get_by_hash(hash_refresh_token(result.refresh_token))
    assert stored.revoked_at is not None


def test_logout_twice_does_not_raise(service):
    """Verify that logging out twice with the same token is accepted."""
    result = service.login("mario@example.com", PASSWORD)

    service.logout(result.refresh_token)
    service.logout(result.refresh_token)


def test_logout_with_an_unknown_token_does_not_raise(service):
    """Verify that logging out with a token that does not exist is silently accepted."""
    service.logout("unknown-token")

#endregion


#region UTC Normalization Tests
def test_ensure_utc_marks_a_naive_datetime_as_utc():
    """Verify that a naive datetime is interpreted as UTC."""
    naive = datetime(2026, 1, 1, 12, 0)

    assert _ensure_utc(naive) == datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_ensure_utc_keeps_an_aware_datetime_unchanged():
    """Verify that a timezone-aware datetime is returned as it is."""
    assert _ensure_utc(NOW) is NOW

#endregion


#region Password Hash Upgrade Tests
def test_login_upgrades_an_outdated_hash(service, repository, user):
    """Verify that login upgrades an outdated password hash after successful authentication.

        The original hash uses weaker Argon2 parameters and should be replaced with
        a hash generated using the application's current password hashing configuration.
    """
    repository.set_password_hash(user.user_id, OUTDATED_HASH)

    service.login("mario@example.com", PASSWORD)

    updated = repository.get_by_id(user.user_id)
    assert updated.password_hash != OUTDATED_HASH
    assert verify_password(PASSWORD, updated.password_hash)


def test_login_keeps_an_up_to_date_hash(service, repository, user):
    """Verify that login does not rehash a password that already meets current requirements."""
    original = user.password_hash

    service.login("mario@example.com", PASSWORD)

    assert repository.get_by_id(user.user_id).password_hash == original

#endregion


#region Clinician Creation Tests
def test_create_stores_an_active_clinician_with_a_hashed_password(clinician):
    """Verify that a created account is an active clinician whose password is stored only as a verifiable hash."""
    assert clinician.role is UserRole.CLINICIAN
    assert clinician.is_active is True
    assert clinician.revoked_at is None
    assert clinician.password_hash != PASSWORD
    assert verify_password(PASSWORD, clinician.password_hash)


def test_create_normalises_the_email(clinician_service):
    """Verify that the email is trimmed and lowercased when the account is created."""
    created = clinician_service.create("  Bianchi@Example.COM ", "Anna Bianchi", PASSWORD)

    assert created.email == "bianchi@example.com"


def test_create_rejects_a_duplicate_email(clinician_service, clinician):
    """Verify that an already registered email cannot be used again, ignoring case."""
    with pytest.raises(DuplicateEmailError):
        clinician_service.create("ROSSI@example.com", "Another Rossi", PASSWORD)

#endregion


#region Clinician Listing Tests
def test_list_returns_only_clinicians_ordered_by_name(clinician_service, admin):
    """Verify that the list excludes administrators and sorts clinicians by full name."""
    clinician_service.create("b@example.com", "Bianchi", PASSWORD)
    clinician_service.create("a@example.com", "Alberti", PASSWORD)

    result = clinician_service.list_clinicians()

    assert [account.full_name for account in result] == ["Alberti", "Bianchi"]


def test_list_includes_revoked_clinicians(clinician_service, clinician):
    """Verify that revoked clinicians stay visible to administrators."""
    clinician_service.revoke(clinician.user_id)

    assert clinician_service.list_clinicians() == [clinician]

#endregion


#region Clinician Update Tests
def test_update_changes_all_the_given_fields(clinician_service, clinician):
    """Verify that email, name and password can be changed together.

        The new password must verify while the old one must not.
    """
    updated = clinician_service.update(
        clinician.user_id,
        email="New.Rossi@Example.com",
        full_name="Mario Rossi Jr",
        password=NEW_PASSWORD,
    )

    assert updated.email == "new.rossi@example.com"
    assert updated.full_name == "Mario Rossi Jr"
    assert verify_password(NEW_PASSWORD, updated.password_hash)
    assert not verify_password(PASSWORD, updated.password_hash)


def test_update_leaves_omitted_fields_untouched(clinician_service, clinician):
    """Verify that fields that are not provided keep their current value."""
    updated = clinician_service.update(clinician.user_id, full_name="Mario R.")

    assert updated.full_name == "Mario R."
    assert updated.email == "rossi@example.com"
    assert verify_password(PASSWORD, updated.password_hash)


def test_update_rejects_an_email_used_by_another_user(clinician_service, clinician):
    """Verify that a duplicate email is reported before any other field is modified."""
    clinician_service.create("bianchi@example.com", "Bianchi", PASSWORD)

    with pytest.raises(DuplicateEmailError):
        clinician_service.update(
            clinician.user_id, email="bianchi@example.com", full_name="Changed"
        )

    assert clinician.full_name == "Mario Rossi"


def test_update_raises_for_an_unknown_user(clinician_service):
    """Verify that updating a nonexistent account is reported as not found."""
    with pytest.raises(UserNotFoundError):
        clinician_service.update(uuid.uuid4(), full_name="Nobody")


def test_update_raises_for_an_administrator(clinician_service, admin):
    """Verify that an administrator cannot be modified through the clinician operations."""
    with pytest.raises(UserNotFoundError):
        clinician_service.update(admin.user_id, full_name="Hacked")

    assert admin.full_name == "Admin"


def test_update_rejects_a_revoked_account(clinician_service, clinician):
    """Verify that a revoked clinician can no longer be modified."""
    clinician_service.revoke(clinician.user_id)

    with pytest.raises(AccountRevokedError):
        clinician_service.update(clinician.user_id, full_name="Changed")

    assert clinician.full_name == "Mario Rossi"

#endregion


#region Clinician Revocation Tests
def test_revoke_disables_the_account_and_stores_the_time(clinician_service, clinician):
    """Verify that revoking a clinician disables the account and records the clock's time."""
    clinician_service.revoke(clinician.user_id)

    assert clinician.is_active is False
    assert _ensure_utc(clinician.revoked_at) == NOW


def test_revoke_revokes_all_the_refresh_tokens_of_the_user(
    clinician_service, repository, refresh_repository, clinician
):
    """Verify that every open refresh token of the revoked clinician is invalidated.

        The token of another user must stay open.
    """
    other = repository.add(
        User(
            email="other@example.com",
            password_hash="not-a-real-hash",
            full_name="Other",
            role=UserRole.CLINICIAN,
        )
    )
    expires = NOW + timedelta(days=7)
    for token_hash, owner in (("a" * 64, clinician), ("b" * 64, clinician), ("c" * 64, other)):
        refresh_repository.add(
            RefreshToken(user_id=owner.user_id, token_hash=token_hash, expires_at=expires)
        )

    clinician_service.revoke(clinician.user_id)

    assert refresh_repository.get_by_hash("a" * 64).revoked_at is not None
    assert refresh_repository.get_by_hash("b" * 64).revoked_at is not None
    assert refresh_repository.get_by_hash("c" * 64).revoked_at is None


def test_revoke_twice_keeps_the_first_revocation_time(clinician_service, clock, clinician):
    """Verify that revoking an already revoked account does not restart the purge period."""
    clinician_service.revoke(clinician.user_id)
    clock.return_value = NOW + timedelta(days=5)

    clinician_service.revoke(clinician.user_id)

    assert _ensure_utc(clinician.revoked_at) == NOW


def test_revoke_raises_for_an_unknown_user(clinician_service):
    """Verify that revoking a nonexistent account is reported as not found."""
    with pytest.raises(UserNotFoundError):
        clinician_service.revoke(uuid.uuid4())


def test_revoke_raises_for_an_administrator(clinician_service, admin):
    """Verify that an administrator can never be revoked through the clinician operations."""
    with pytest.raises(UserNotFoundError):
        clinician_service.revoke(admin.user_id)

    assert admin.is_active is True


def test_revoked_clinician_can_no_longer_login_or_refresh(
    service, clinician_service, clinician
):
    """Verify that revocation closes both the login and the refresh of an existing session."""
    session_tokens = service.login("rossi@example.com", PASSWORD)

    clinician_service.revoke(clinician.user_id)

    with pytest.raises(InvalidCredentialsError):
        service.login("rossi@example.com", PASSWORD)
    with pytest.raises(InvalidTokenError):
        service.refresh(session_tokens.refresh_token)

def test_revoke_notifies_once_with_the_user_id(notifying_service, on_revoked, clinician):
    """Verify that the callback receives the identifier of the revoked clinician."""
    notifying_service.revoke(clinician.user_id)

    on_revoked.assert_called_once_with(clinician.user_id)


def test_revoking_again_does_not_notify_again(notifying_service, on_revoked, clinician):
    """Verify that revoking an already revoked account does not repeat the notice."""
    notifying_service.revoke(clinician.user_id)
    notifying_service.revoke(clinician.user_id)

    on_revoked.assert_called_once_with(clinician.user_id)


def test_revoke_of_an_unknown_user_does_not_notify(notifying_service, on_revoked):
    """Verify that nothing is announced when the account does not exist."""
    with pytest.raises(UserNotFoundError):
        notifying_service.revoke(uuid.uuid4())

    on_revoked.assert_not_called()


def test_revoke_of_an_administrator_does_not_notify(notifying_service, on_revoked, admin):
    """Verify that nothing is announced when the target is an administrator."""
    with pytest.raises(UserNotFoundError):
        notifying_service.revoke(admin.user_id)

    on_revoked.assert_not_called()


def test_notice_is_sent_after_the_revocation_is_stored(
    notifying_service, on_revoked, repository, clinician
):
    """Verify that the gateway is told only once the revocation is already persisted."""
    seen = []
    on_revoked.side_effect = lambda user_id: seen.append(
        repository.get_by_id(user_id).revoked_at
    )

    notifying_service.revoke(clinician.user_id)

    assert len(seen) == 1
    assert _ensure_utc(seen[0]) == NOW

#endregion


#region Retention Period Tests
def test_retention_is_disabled_by_default(clinician_service):
    """Verify that no retention period is configured until an administrator sets one."""
    assert clinician_service.get_retention_days() is None


def test_set_retention_days_stores_the_value(clinician_service):
    """Verify that a new retention period is returned and read back."""
    assert clinician_service.set_retention_days(30) == 30
    assert clinician_service.get_retention_days() == 30


def test_set_retention_days_replaces_the_previous_value(clinician_service):
    """Verify that setting the retention period again overwrites the previous one."""
    clinician_service.set_retention_days(30)

    clinician_service.set_retention_days(60)

    assert clinician_service.get_retention_days() == 60


def test_set_retention_days_to_none_disables_the_purge(clinician_service, settings_repository):
    """Verify that passing None disables the purge and removes the stored setting."""
    clinician_service.set_retention_days(30)

    assert clinician_service.set_retention_days(None) is None

    assert clinician_service.get_retention_days() is None
    assert settings_repository.get(RETENTION_SETTING_KEY) is None


@pytest.mark.parametrize("days", [0, -5])
def test_set_retention_days_rejects_values_below_one(clinician_service, days):
    """Verify that a period shorter than one day is rejected and nothing is stored."""
    with pytest.raises(ValueError):
        clinician_service.set_retention_days(days)

    assert clinician_service.get_retention_days() is None


@pytest.mark.parametrize("stored", ["abc", "", "0", "-3"])
def test_get_retention_days_treats_an_invalid_stored_value_as_disabled(
    clinician_service, settings_repository, stored
):
    """Verify that a corrupted stored value disables the purge instead of raising or purging."""
    settings_repository.set(RETENTION_SETTING_KEY, stored)

    assert clinician_service.get_retention_days() is None

#endregion


#region Purge Tests
def test_purge_does_nothing_when_retention_is_disabled(
    clinician_service, clock, repository, clinician
):
    """Verify that nothing is deleted while the purge is disabled, however old the revocation is."""
    clinician_service.revoke(clinician.user_id)
    clock.return_value = NOW + timedelta(days=1000)

    assert clinician_service.purge() == 0
    assert repository.get_by_email("rossi@example.com") is not None


def test_purge_deletes_clinicians_revoked_longer_ago_than_the_retention(
    clinician_service, clock, repository, refresh_repository, clinician
):
    """Verify that an expired revoked clinician is deleted together with its refresh tokens."""
    refresh_repository.add(
        RefreshToken(
            user_id=clinician.user_id,
            token_hash="a" * 64,
            expires_at=NOW + timedelta(days=7),
        )
    )
    clinician_service.set_retention_days(30)
    clinician_service.revoke(clinician.user_id)
    clock.return_value = NOW + timedelta(days=31)

    deleted = clinician_service.purge()

    assert deleted == 1
    assert repository.get_by_email("rossi@example.com") is None
    assert refresh_repository.get_by_hash("a" * 64) is None


def test_purge_keeps_clinicians_revoked_within_the_retention(
    clinician_service, clock, repository, clinician
):
    """Verify that a revoked clinician is kept until the retention period has elapsed."""
    clinician_service.set_retention_days(30)
    clinician_service.revoke(clinician.user_id)
    clock.return_value = NOW + timedelta(days=29)

    assert clinician_service.purge() == 0
    assert repository.get_by_email("rossi@example.com") is not None


def test_purge_never_deletes_active_clinicians_or_administrators(
    clinician_service, clock, repository, clinician, admin
):
    """Verify that active accounts and administrators survive a purge, however much time passes."""
    clinician_service.set_retention_days(1)
    clock.return_value = NOW + timedelta(days=1000)

    assert clinician_service.purge() == 0
    assert repository.get_by_email("rossi@example.com") is not None
    assert repository.get_by_email("admin@example.com") is not None

#endregion