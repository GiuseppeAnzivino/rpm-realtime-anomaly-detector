"""
TEST SUITE (UNIT TESTS)
Description: Contains unit tests for validating the UserRepository, RefreshTokenRepository and SettingsRepository implementations and the email normalization utility of the Auth-Service microservice.
Responsibility: Verifies user creation, retrieval, updates, deletion, email normalization, duplicate email handling, transaction rollback, database integrity constraints, behavior when requested users do not exist, refresh token creation, lookup and atomic revocation, revocation of all the tokens of a user, listing by role, account revocation, purge of old revoked clinicians and runtime settings.
Independence: Uses pytest, SQLAlchemy, and an isolated in-memory SQLite database to test repository operations without requiring an external database instance or other application services.
"""

import uuid
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from business.exceptions import DuplicateEmailError, UserNotFoundError
from data.models import AppSetting, Base, RefreshToken, User, UserRole
from data.repository import RefreshTokenRepository, UserRepository,SettingsRepository, normalise_email


#region Test Configuration

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
TOKEN_HASH = "a" * 64

#endregion


#region Test Fixtures

@pytest.fixture(name="session")
def fixture_session():
    """
        Provide a database session backed by an isolated in-memory SQLite database.

        Creates all ORM tables before yielding the session and disposes of the
        database engine after the test completes.

        Yields:
            Session: An active SQLAlchemy session connected to the test database.
    """
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture(name="repository")
def fixture_repository(session):
    """
        Provide a UserRepository instance using the test database session.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Returns:
            UserRepository: The repository configured for the current test.
    """
    return UserRepository(session)


@pytest.fixture(name="refresh_repository")
def fixture_refresh_repository(session):
    """
        Provide a RefreshTokenRepository instance using the test database session.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Returns:
            RefreshTokenRepository: The repository configured for the current test.
    """
    return RefreshTokenRepository(session)


@pytest.fixture(name="make_user")
def fixture_make_user():
    """
        Provide a reusable User constructor with default test account attributes.

        Returns:
            partial: A partially configured User constructor requiring only
                the account-specific fields, such as email.
    """
    return partial(
        User,
        password_hash="not-a-real-hash",
        full_name="Test User",
        role=UserRole.CLINICIAN,
    )


@pytest.fixture(name="created_user")
def fixture_created_user(repository, make_user):
    """
        Provide a user account already persisted through the repository.

        Args:
            repository: The repository used to create the test account.
            make_user: The partially configured User constructor.

        Returns:
            User: The persisted test user with generated fields populated.
    """
    return repository.add(make_user(email="rossi@example.com"))


@pytest.fixture(name="stored_token")
def fixture_stored_token(refresh_repository, created_user):
    """
        Provide a refresh token already persisted through the repository.

        Args:
            refresh_repository: The repository used to create the test token.
            created_user: The user owning the token.

        Returns:
            RefreshToken: The persisted token with generated fields populated.
    """
    return refresh_repository.add(
        RefreshToken(
            user_id=created_user.user_id,
            token_hash=TOKEN_HASH,
            expires_at=NOW + timedelta(days=7),
        )
    )


@pytest.fixture(name="settings_repository")
def fixture_settings_repository(session):
    """
        Provide a SettingsRepository instance using the test database session.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Returns:
            SettingsRepository: The repository configured for the current test.
    """
    return SettingsRepository(session)


#endregion


#region Email Normalization Tests

def test_normalise_email_trims_and_lowercases():
    """
        Verify that email normalization removes surrounding whitespace
        and converts uppercase characters to lowercase.

        Asserts:
            The normalized address matches the expected canonical representation.
    """
    assert normalise_email("  Dr.Rossi@Example.COM ") == "dr.rossi@example.com"


#endregion


#region User Creation Tests

def test_add_persists_user_with_generated_fields(created_user):
    """
        Verify that adding a user persists the account and populates
        its automatically generated fields.

        Args:
            created_user: A user account already persisted through the repository.

        Asserts:
            The user has a valid UUID, an active status by default,
            and a non-null creation timestamp.
    """
    assert isinstance(created_user.user_id, uuid.UUID)
    assert created_user.is_active is True
    assert created_user.created_at is not None


def test_add_stores_normalised_email(repository, make_user):
    """
        Verify that the repository normalizes an email before persisting a user.

        Args:
            repository: The repository used to persist the test account.
            make_user: The partially configured User constructor.

        Asserts:
            The stored email contains no surrounding whitespace and
            uses lowercase characters.
    """
    user = repository.add(make_user(email="  Bianchi@Example.COM "))

    assert user.email == "bianchi@example.com"


def test_add_rejects_duplicate_email(repository, session, make_user, created_user):
    """
        Verify that creating a user with an already registered email is rejected.

        Args:
            repository: The repository used to perform the insertion.
            session: The SQLAlchemy session used to inspect database contents.
            make_user: The partially configured User constructor.
            created_user: The existing user whose email is already registered.

        Asserts:
            DuplicateEmailError is raised and the database retains only
            the original user account.
    """
    with pytest.raises(DuplicateEmailError):
        repository.add(make_user(email="rossi@example.com"))

    assert session.scalar(select(func.count()).select_from(User)) == 1


def test_add_rejects_duplicate_email_ignoring_case(repository, make_user, created_user):
    """
        Verify that duplicate email detection is case-insensitive.

        Args:
            repository: The repository used to perform the insertion.
            make_user: The partially configured User constructor.
            created_user: The existing user whose email is already registered.

        Asserts:
            An email matching an existing address after normalization
            raises DuplicateEmailError.
    """
    with pytest.raises(DuplicateEmailError):
        repository.add(make_user(email="ROSSI@example.com"))


def test_add_reraises_other_integrity_errors(repository, make_user):
    """
        Verify that integrity violations unrelated to duplicate emails
        are propagated as SQLAlchemy IntegrityError exceptions.

        Args:
            repository: The repository used to perform the insertion.
            make_user: The partially configured User constructor.

        Asserts:
            An insertion violating the non-nullable role constraint
            raises IntegrityError rather than DuplicateEmailError.
    """
    with pytest.raises(IntegrityError):
        repository.add(make_user(email="verdi@example.com", role=None))


def test_repository_stays_usable_after_a_failed_add(repository, make_user, created_user):
    """
        Verify that the repository remains usable after a failed insertion.

        Args:
            repository: The repository used to perform both insertions.
            make_user: The partially configured User constructor.
            created_user: The existing user whose email causes the first insertion to fail.

        Asserts:
            After the duplicate email error, a subsequent valid insertion
            succeeds and the new account is persisted correctly.
    """
    with pytest.raises(DuplicateEmailError):
        repository.add(make_user(email="rossi@example.com"))

    created = repository.add(make_user(email="bianchi@example.com"))

    assert created.email == "bianchi@example.com"


#endregion


#region User Retrieval Tests

def test_get_by_id_returns_the_user(repository, created_user):
    """
        Verify that an existing user can be retrieved by its UUID.

        Args:
            repository: The repository used to retrieve the account.
            created_user: The existing persisted user.

        Asserts:
            The returned object is the same user instance already present
            in the current SQLAlchemy session.
    """
    assert repository.get_by_id(created_user.user_id) is created_user


def test_get_by_id_returns_none_for_unknown_id(repository):
    """
        Verify that retrieving a nonexistent user identifier returns None.

        Args:
            repository: The repository used to perform the lookup.

        Asserts:
            The lookup returns None when no matching user exists.
    """
    assert repository.get_by_id(uuid.uuid4()) is None


def test_get_by_email_ignores_case_and_whitespace(repository, created_user):
    """
        Verify that email-based retrieval ignores capitalization
        and surrounding whitespace.

        Args:
            repository: The repository used to perform the lookup.
            created_user: The existing persisted user.

        Asserts:
            The normalized lookup resolves to the existing user account.
    """
    assert repository.get_by_email(" ROSSI@example.com ") is created_user


def test_get_by_email_returns_none_for_unknown_email(repository):
    """
        Verify that retrieving a nonexistent email address returns None.

        Args:
            repository: The repository used to perform the lookup.

        Asserts:
            The lookup returns None when no matching email exists.
    """
    assert repository.get_by_email("nobody@example.com") is None


#endregion


#region User Update Tests

def test_set_email_stores_the_normalised_email(repository, created_user):
    """
        Verify that updating a user's email stores its normalized representation.

        Args:
            repository: The repository used to update and retrieve the account.
            created_user: The existing persisted user.

        Asserts:
            The updated address is normalized, the new address resolves
            to the user, and the previous address no longer matches.
    """
    updated = repository.set_email(created_user.user_id, "  New.Rossi@Example.COM ")

    assert updated.email == "new.rossi@example.com"
    assert repository.get_by_email("new.rossi@example.com") is updated
    assert repository.get_by_email("rossi@example.com") is None


def test_set_email_accepts_the_users_own_email(repository, created_user):
    """
        Verify that a user can retain their own email address without triggering
        a duplicate email error.

        Args:
            repository: The repository used to update the account.
            created_user: The existing persisted user.

        Asserts:
            The operation succeeds and stores the normalized email address.
    """
    updated = repository.set_email(created_user.user_id, "ROSSI@example.com")

    assert updated.email == "rossi@example.com"


def test_set_email_rejects_an_email_used_by_another_user(
    repository, make_user, created_user
):
    """
        Verify that an email address already assigned to another user
        cannot be reused during an update.

        Args:
            repository: The repository used to perform the update.
            make_user: The partially configured User constructor.
            created_user: The existing user whose email must remain unchanged.

        Asserts:
            DuplicateEmailError is raised and the second user's original
            email address is preserved.
    """
    other = repository.add(make_user(email="bianchi@example.com"))

    with pytest.raises(DuplicateEmailError):
        repository.set_email(other.user_id, "Rossi@example.com")

    assert repository.get_by_id(other.user_id).email == "bianchi@example.com"


def test_set_full_name_updates_the_user(repository, created_user):
    """
        Verify that the repository updates an existing user's full name.

        Args:
            repository: The repository used to perform the update.
            created_user: The existing persisted user.

        Asserts:
            The returned user contains the newly assigned full name.
    """
    updated = repository.set_full_name(created_user.user_id, "Mario Rossi")

    assert updated.full_name == "Mario Rossi"


def test_set_role_updates_the_user(repository, created_user):
    """
        Verify that the repository updates an existing user's application role.

        Args:
            repository: The repository used to perform the update.
            created_user: The existing persisted user.

        Asserts:
            The returned user has the ADMIN role after the update.
    """
    updated = repository.set_role(created_user.user_id, UserRole.ADMIN)

    assert updated.role is UserRole.ADMIN


def test_set_active_disables_and_enables_the_user(repository, created_user):
    """
        Verify that the repository can both disable and re-enable a user account.

        Args:
            repository: The repository used to perform the updates.
            created_user: The existing persisted user.

        Asserts:
            The account status reflects each successive update.
    """
    disabled = repository.set_active(created_user.user_id, False)
    assert disabled.is_active is False

    enabled = repository.set_active(created_user.user_id, True)
    assert enabled.is_active is True


def test_set_password_hash_replaces_the_hash(repository, created_user):
    """
        Verify that the repository replaces an existing user's password hash.

        Args:
            repository: The repository used to perform the update.
            created_user: The existing persisted user.

        Asserts:
            The returned user contains the newly assigned password hash.
    """
    updated = repository.set_password_hash(created_user.user_id, "another-hash")

    assert updated.password_hash == "another-hash"


def test_setter_reraises_other_integrity_errors(repository, created_user):
    """
        Verify that attribute updates propagate integrity errors unrelated
        to duplicate email addresses.

        Args:
            repository: The repository used to perform the update.
            created_user: The existing persisted user.

        Asserts:
            Setting a non-nullable full name to None raises IntegrityError
            and the previous persisted value remains unchanged after rollback.
    """
    with pytest.raises(IntegrityError):
        repository.set_full_name(created_user.user_id, None)

    assert repository.get_by_id(created_user.user_id).full_name == "Test User"


#endregion


#region Missing User Handling Tests

@pytest.mark.parametrize(
    "method, value",
    [
        ("set_email", "someone@example.com"),
        ("set_full_name", "Someone"),
        ("set_role", UserRole.ADMIN),
        ("set_active", False),
        ("set_password_hash", "a-hash"),
    ],
)
def test_setters_raise_for_unknown_user(repository, method, value):
    """
        Verify that all user update methods reject nonexistent user identifiers.

        Args:
            repository: The repository used to perform the update.
            method: The name of the update method to invoke.
            value: The replacement value passed to the selected method.

        Asserts:
            Every parametrized update operation raises UserNotFoundError
            when the specified user identifier does not exist.
    """
    with pytest.raises(UserNotFoundError):
        getattr(repository, method)(uuid.uuid4(), value)


#endregion


#region User Deletion Tests

def test_remove_deletes_the_user(repository, session, created_user):
    """
        Verify that removing an existing user permanently deletes its database record.

        Args:
            repository: The repository used to delete the account.
            session: The SQLAlchemy session used to inspect database contents.
            created_user: The existing persisted user to delete.

        Asserts:
            No user records remain in the database after deletion.
    """
    repository.remove(created_user.user_id)

    assert session.scalar(select(func.count()).select_from(User)) == 0


def test_remove_raises_for_unknown_user(repository):
    """
        Verify that attempting to remove a nonexistent user raises an application error.

        Args:
            repository: The repository used to perform the deletion.

        Asserts:
            UserNotFoundError is raised when the specified identifier
            does not match any existing user.
    """
    with pytest.raises(UserNotFoundError):
        repository.remove(uuid.uuid4())


#endregion


#region Refresh Token Creation and Retrieval Tests

def test_add_token_persists_it_with_generated_fields(stored_token, created_user):
    """
        Verify that adding a refresh token persists it and populates
        its automatically generated fields.

        Args:
            stored_token: A refresh token already persisted through the repository.
            created_user: The user owning the token.

        Asserts:
            The token has a valid UUID, belongs to the user, has a creation
            timestamp and is not revoked.
    """
    assert isinstance(stored_token.token_id, uuid.UUID)
    assert stored_token.user_id == created_user.user_id
    assert stored_token.created_at is not None
    assert stored_token.revoked_at is None


def test_add_token_rejects_a_duplicate_hash(refresh_repository, created_user, stored_token):
    """
        Verify that two refresh tokens cannot share the same hash.

        Args:
            refresh_repository: The repository used to perform the insertion.
            created_user: The user owning the tokens.
            stored_token: The existing token whose hash is already stored.

        Asserts:
            The unique constraint on the hash raises IntegrityError.
    """
    with pytest.raises(IntegrityError):
        refresh_repository.add(
            RefreshToken(
                user_id=created_user.user_id,
                token_hash=TOKEN_HASH,
                expires_at=NOW + timedelta(days=7),
            )
        )


def test_get_by_hash_returns_the_token(refresh_repository, stored_token):
    """
        Verify that an existing refresh token can be retrieved by its hash.

        Args:
            refresh_repository: The repository used to retrieve the token.
            stored_token: The existing persisted token.

        Asserts:
            The returned object is the same token instance already present
            in the current SQLAlchemy session.
    """
    assert refresh_repository.get_by_hash(TOKEN_HASH) is stored_token


def test_get_by_hash_returns_none_for_unknown_hash(refresh_repository):
    """
        Verify that retrieving a nonexistent token hash returns None.

        Args:
            refresh_repository: The repository used to perform the lookup.

        Asserts:
            The lookup returns None when no matching token exists.
    """
    assert refresh_repository.get_by_hash("b" * 64) is None


#endregion


#region Refresh Token Revocation Tests

def test_revoke_sets_revoked_at_and_returns_true(refresh_repository, stored_token):
    """
        Verify that revoking an active token stores the revocation time.

        Args:
            refresh_repository: The repository used to revoke the token.
            stored_token: The existing persisted token.

        Asserts:
            The operation returns True and the token carries the revocation time.
    """
    revoked = refresh_repository.revoke(TOKEN_HASH, NOW)

    found = refresh_repository.get_by_hash(TOKEN_HASH)
    assert revoked is True
    assert found.revoked_at.replace(tzinfo=timezone.utc) == NOW


def test_revoke_twice_returns_false_and_keeps_the_first_time(
    refresh_repository, stored_token
):
    """
        Verify that revoking an already revoked token changes nothing.

        Args:
            refresh_repository: The repository used to revoke the token.
            stored_token: The existing persisted token.

        Asserts:
            The second call returns False and the original revocation time is kept.
    """
    refresh_repository.revoke(TOKEN_HASH, NOW)

    second = refresh_repository.revoke(TOKEN_HASH, NOW + timedelta(hours=1))

    found = refresh_repository.get_by_hash(TOKEN_HASH)
    assert second is False
    assert found.revoked_at.replace(tzinfo=timezone.utc) == NOW


def test_revoke_unknown_hash_returns_false(refresh_repository):
    """
        Verify that revoking a token that does not exist is not an error.

        Args:
            refresh_repository: The repository used to perform the revocation.

        Asserts:
            The operation returns False and raises nothing.
    """
    assert refresh_repository.revoke("b" * 64, NOW) is False


#endregion

#region User Listing Tests

def test_list_by_role_returns_only_that_role_ordered_by_name(repository, make_user):
    """
        Verify that only users with the requested role are returned, sorted by full name.

        Args:
            repository: The repository used to list the accounts.
            make_user: The partially configured User constructor.

        Asserts:
            The administrator is excluded and the clinicians are in alphabetical order.
    """
    repository.add(make_user(email="b@example.com", full_name="Bianchi"))
    repository.add(make_user(email="a@example.com", full_name="Alberti"))
    repository.add(make_user(email="admin@example.com", full_name="Admin", role=UserRole.ADMIN))

    result = repository.list_by_role(UserRole.CLINICIAN)

    assert [user.full_name for user in result] == ["Alberti", "Bianchi"]


def test_list_by_role_returns_an_empty_list_when_none_match(repository):
    """
        Verify that an empty list is returned when no user has the role.

        Args:
            repository: The repository used to list the accounts.

        Asserts:
            The result is an empty list.
    """
    assert repository.list_by_role(UserRole.CLINICIAN) == []


#endregion


#region Account Revocation Tests

def test_set_revoked_disables_the_account_and_stores_the_time(repository, created_user):
    """
        Verify that revoking an account sets both the disabled flag and the revocation time.

        Args:
            repository: The repository used to revoke the account.
            created_user: The existing persisted user.

        Asserts:
            The account is inactive and carries the revocation time.
    """
    updated = repository.set_revoked(created_user.user_id, NOW)

    assert updated.is_active is False
    assert updated.revoked_at.replace(tzinfo=timezone.utc) == NOW


def test_set_revoked_raises_for_unknown_user(repository):
    """
        Verify that revoking a nonexistent user raises an application error.

        Args:
            repository: The repository used to perform the revocation.

        Asserts:
            UserNotFoundError is raised.
    """
    with pytest.raises(UserNotFoundError):
        repository.set_revoked(uuid.uuid4(), NOW)


#endregion


#region Revoked Account Purge Tests

def test_purge_deletes_old_revoked_clinicians_and_their_tokens(
    repository, refresh_repository, make_user
):
    """
        Verify that a clinician revoked before the cutoff is deleted with its refresh tokens.

        Args:
            repository: The repository used to purge the accounts.
            refresh_repository: The repository used to inspect the tokens.
            make_user: The partially configured User constructor.

        Asserts:
            One account is deleted and neither the account nor its token remain.
    """
    old = repository.add(
        make_user(email="old@example.com", is_active=False, revoked_at=NOW - timedelta(days=40))
    )
    refresh_repository.add(
        RefreshToken(user_id=old.user_id, token_hash=TOKEN_HASH, expires_at=NOW + timedelta(days=7))
    )

    deleted = repository.purge_revoked_clinicians(NOW - timedelta(days=30))

    assert deleted == 1
    assert repository.get_by_email("old@example.com") is None
    assert refresh_repository.get_by_hash(TOKEN_HASH) is None


def test_purge_keeps_recent_active_and_admin_accounts(repository, make_user):
    """
        Verify that only old revoked clinicians are eligible for deletion.

        Args:
            repository: The repository used to purge the accounts.
            make_user: The partially configured User constructor.

        Asserts:
            Nothing is deleted when the accounts are recently revoked, active,
            or administrators, even if the administrator was revoked long ago.
    """
    repository.add(
        make_user(email="recent@example.com", is_active=False, revoked_at=NOW - timedelta(days=5))
    )
    repository.add(make_user(email="active@example.com"))
    repository.add(
        make_user(
            email="admin@example.com",
            role=UserRole.ADMIN,
            is_active=False,
            revoked_at=NOW - timedelta(days=400),
        )
    )

    deleted = repository.purge_revoked_clinicians(NOW - timedelta(days=30))

    assert deleted == 0
    for email in ("recent@example.com", "active@example.com", "admin@example.com"):
        assert repository.get_by_email(email) is not None


def test_purge_ignores_disabled_accounts_without_a_revocation_time(repository, make_user):
    """
        Verify that a disabled clinician with no revocation time is never purged.

        Args:
            repository: The repository used to purge the accounts.
            make_user: The partially configured User constructor.

        Asserts:
            Nothing is deleted and the account is still present.
    """
    repository.add(make_user(email="legacy@example.com", is_active=False))

    assert repository.purge_revoked_clinicians(NOW) == 0
    assert repository.get_by_email("legacy@example.com") is not None


def test_purge_returns_zero_when_there_is_nothing_to_delete(repository):
    """
        Verify that purging an empty database deletes nothing.

        Args:
            repository: The repository used to purge the accounts.

        Asserts:
            The operation returns zero.
    """
    assert repository.purge_revoked_clinicians(NOW) == 0


#endregion


#region Refresh Token Bulk Revocation Tests

def test_revoke_all_for_user_revokes_only_that_users_open_tokens(
    repository, refresh_repository, make_user, created_user
):
    """
        Verify that only the unrevoked tokens of the given user are revoked.

        Args:
            repository: The repository used to create a second user.
            refresh_repository: The repository used to revoke and inspect the tokens.
            make_user: The partially configured User constructor.
            created_user: The user whose tokens are revoked.

        Asserts:
            Two open tokens are revoked, the already revoked one is left untouched
            and the token of the other user stays open.
    """
    other = repository.add(make_user(email="other@example.com"))
    expires = NOW + timedelta(days=7)
    earlier = NOW - timedelta(days=1)
    for token_hash, owner, revoked_at in (
        ("a" * 64, created_user, None),
        ("b" * 64, created_user, None),
        ("c" * 64, created_user, earlier),
        ("d" * 64, other, None),
    ):
        refresh_repository.add(
            RefreshToken(
                user_id=owner.user_id,
                token_hash=token_hash,
                expires_at=expires,
                revoked_at=revoked_at,
            )
        )

    count = refresh_repository.revoke_all_for_user(created_user.user_id, NOW)

    assert count == 2
    assert refresh_repository.get_by_hash("a" * 64).revoked_at is not None
    assert refresh_repository.get_by_hash("b" * 64).revoked_at is not None
    assert refresh_repository.get_by_hash("c" * 64).revoked_at.replace(tzinfo=timezone.utc) == earlier
    assert refresh_repository.get_by_hash("d" * 64).revoked_at is None


def test_revoke_all_for_user_returns_zero_without_open_tokens(refresh_repository, created_user):
    """
        Verify that a user with no open tokens yields a count of zero.

        Args:
            refresh_repository: The repository used to revoke the tokens.
            created_user: The existing persisted user, without tokens.

        Asserts:
            The operation returns zero.
    """
    assert refresh_repository.revoke_all_for_user(created_user.user_id, NOW) == 0


#endregion


#region Settings Repository Tests

def test_setting_is_none_when_not_set(settings_repository):
    """
        Verify that reading an unknown setting returns None.

        Args:
            settings_repository: The repository used to read the setting.

        Asserts:
            The lookup returns None.
    """
    assert settings_repository.get("missing") is None


def test_setting_can_be_created_and_read(settings_repository):
    """
        Verify that a new setting is stored and read back.

        Args:
            settings_repository: The repository used to store the setting.

        Asserts:
            The stored value is returned.
    """
    settings_repository.set("revoked_retention_days", "30")

    assert settings_repository.get("revoked_retention_days") == "30"


def test_setting_set_replaces_an_existing_value(settings_repository, session):
    """
        Verify that setting an existing key overwrites it without creating a duplicate.

        Args:
            settings_repository: The repository used to store the setting.
            session: The SQLAlchemy session used to inspect database contents.

        Asserts:
            The new value is returned and only one row exists.
    """
    settings_repository.set("k", "1")

    settings_repository.set("k", "2")

    assert settings_repository.get("k") == "2"
    assert session.scalar(select(func.count()).select_from(AppSetting)) == 1


def test_setting_delete_removes_it(settings_repository):
    """
        Verify that a deleted setting is no longer returned.

        Args:
            settings_repository: The repository used to store and delete the setting.

        Asserts:
            The lookup returns None after the deletion.
    """
    settings_repository.set("k", "1")

    settings_repository.delete("k")

    assert settings_repository.get("k") is None


def test_setting_delete_of_a_missing_key_is_not_an_error(settings_repository):
    """
        Verify that deleting an unknown key does nothing.

        Args:
            settings_repository: The repository used to delete the setting.

        Asserts:
            No exception is raised.
    """
    settings_repository.delete("missing")


#endregion
