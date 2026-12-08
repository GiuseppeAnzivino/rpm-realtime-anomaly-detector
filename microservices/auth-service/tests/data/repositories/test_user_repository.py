"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for validating the UserRepository implementation and the email normalization utility of the Auth-Service microservice.
    Responsibility: Verifies user creation, retrieval, updates, deletion, email normalization, duplicate email handling, transaction rollback, database integrity constraints, behavior when requested users do not exist, listing by role, account revocation and purge of old revoked clinicians.
    Independence: Uses pytest, SQLAlchemy, and an isolated in-memory SQLite database to test repository operations without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import datetime, timedelta, timezone

# Third-party testing and ORM imports
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

# Internal application import
from exceptions import DuplicateEmailError, UserNotFoundError
from data.enums import UserRole
from data.models import RefreshToken, User
from data.repositories.user_repository import normalise_email
from data.repositories import RefreshTokenRepository, UserRepository

#endregion

#region Test Configuration

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
TOKEN_HASH = "a" * 64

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


def test_add_stores_normalised_email(repository, build_user):
    """
        Verify that the repository normalizes an email before persisting a user.

        Args:
            repository: The repository used to persist the test account.
            build_user: The partially configured User constructor.

        Asserts:
            The stored email contains no surrounding whitespace and
            uses lowercase characters.
    """
    user = repository.add(build_user(email="  Bianchi@Example.COM "))

    assert user.email == "bianchi@example.com"


def test_add_rejects_duplicate_email(repository, session, build_user, created_user):
    """
        Verify that creating a user with an already registered email is rejected.

        Args:
            repository: The repository used to perform the insertion.
            session: The SQLAlchemy session used to inspect database contents.
            build_user: The partially configured User constructor.
            created_user: The existing user whose email is already registered.

        Asserts:
            DuplicateEmailError is raised and the database retains only
            the original user account.
    """
    with pytest.raises(DuplicateEmailError):
        repository.add(build_user(email="rossi@example.com"))

    assert session.scalar(select(func.count()).select_from(User)) == 1


def test_add_rejects_duplicate_email_ignoring_case(repository, build_user, created_user):
    """
        Verify that duplicate email detection is case-insensitive.

        Args:
            repository: The repository used to perform the insertion.
            build_user: The partially configured User constructor.
            created_user: The existing user whose email is already registered.

        Asserts:
            An email matching an existing address after normalization
            raises DuplicateEmailError.
    """
    with pytest.raises(DuplicateEmailError):
        repository.add(build_user(email="ROSSI@example.com"))


def test_add_reraises_other_integrity_errors(repository, build_user):
    """
        Verify that integrity violations unrelated to duplicate emails
        are propagated as SQLAlchemy IntegrityError exceptions.

        Args:
            repository: The repository used to perform the insertion.
            build_user: The partially configured User constructor.

        Asserts:
            An insertion violating the non-nullable role constraint
            raises IntegrityError rather than DuplicateEmailError.
    """
    with pytest.raises(IntegrityError):
        repository.add(build_user(email="verdi@example.com", role=None))


def test_repository_stays_usable_after_a_failed_add(repository, build_user, created_user):
    """
        Verify that the repository remains usable after a failed insertion.

        Args:
            repository: The repository used to perform both insertions.
            build_user: The partially configured User constructor.
            created_user: The existing user whose email causes the first insertion to fail.

        Asserts:
            After the duplicate email error, a subsequent valid insertion
            succeeds and the new account is persisted correctly.
    """
    with pytest.raises(DuplicateEmailError):
        repository.add(build_user(email="rossi@example.com"))

    created = repository.add(build_user(email="bianchi@example.com"))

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


def test_list_by_role_returns_only_that_role_ordered_by_name(repository, build_user):
    """
        Verify that only users with the requested role are returned, sorted by full name.

        Args:
            repository: The repository used to list the accounts.
            build_user: The partially configured User constructor.

        Asserts:
            The administrator is excluded and the clinicians are in alphabetical order.
    """
    repository.add(build_user(email="b@example.com", full_name="Bianchi"))
    repository.add(build_user(email="a@example.com", full_name="Alberti"))
    repository.add(build_user(email="admin@example.com", full_name="Admin", role=UserRole.ADMIN))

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
    repository, build_user, created_user
):
    """
        Verify that an email address already assigned to another user
        cannot be reused during an update.

        Args:
            repository: The repository used to perform the update.
            build_user: The partially configured User constructor.
            created_user: The existing user whose email must remain unchanged.

        Asserts:
            DuplicateEmailError is raised and the second user's original
            email address is preserved.
    """
    other = repository.add(build_user(email="bianchi@example.com"))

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


@pytest.mark.parametrize(
    "method, value",
    [
        ("set_email", "someone@example.com"),
        ("set_full_name", "Someone"),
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

def test_remove_also_deletes_the_refresh_tokens_of_the_user(
    foreign_key_session, build_user, clinician_email, now
):
    """Verify that removing a user also removes its refresh tokens when foreign keys are enforced."""
    users = UserRepository(foreign_key_session)
    tokens = RefreshTokenRepository(foreign_key_session)
    user = users.add(build_user(email=clinician_email))
    tokens.add(
        RefreshToken(
            user_id=user.user_id,
            token_hash="a" * 64,
            expires_at=now + timedelta(days=7),
        )
    )

    users.remove(user.user_id)

    assert tokens.get_by_hash("a" * 64) is None

#endregion

#region Revoked Account Purge Tests

def test_purge_deletes_old_revoked_clinicians_and_their_tokens(
    repository, refresh_repository, build_user
):
    """
        Verify that a clinician revoked before the cutoff is deleted with its refresh tokens.

        Args:
            repository: The repository used to purge the accounts.
            refresh_repository: The repository used to inspect the tokens.
            build_user: The partially configured User constructor.

        Asserts:
            One account is deleted and neither the account nor its token remain.
    """
    old = repository.add(
        build_user(email="old@example.com", is_active=False, revoked_at=NOW - timedelta(days=40))
    )
    refresh_repository.add(
        RefreshToken(user_id=old.user_id, token_hash=TOKEN_HASH, expires_at=NOW + timedelta(days=7))
    )

    deleted = repository.purge_revoked_clinicians(NOW - timedelta(days=30))

    assert deleted == 1
    assert repository.get_by_email("old@example.com") is None
    assert refresh_repository.get_by_hash(TOKEN_HASH) is None


def test_purge_keeps_recent_active_and_admin_accounts(repository, build_user):
    """
        Verify that only old revoked clinicians are eligible for deletion.

        Args:
            repository: The repository used to purge the accounts.
            build_user: The partially configured User constructor.

        Asserts:
            Nothing is deleted when the accounts are recently revoked, active,
            or administrators, even if the administrator was revoked long ago.
    """
    repository.add(
        build_user(email="recent@example.com", is_active=False, revoked_at=NOW - timedelta(days=5))
    )
    repository.add(build_user(email="active@example.com"))
    repository.add(
        build_user(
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


def test_purge_ignores_disabled_accounts_without_a_revocation_time(repository, build_user):
    """
        Verify that a disabled clinician with no revocation time is never purged.

        Args:
            repository: The repository used to purge the accounts.
            build_user: The partially configured User constructor.

        Asserts:
            Nothing is deleted and the account is still present.
    """
    repository.add(build_user(email="legacy@example.com", is_active=False))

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
