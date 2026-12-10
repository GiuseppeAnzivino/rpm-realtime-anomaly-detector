"""TEST SUITE (CLINICIAN SERVICE TESTS)
    Description: Validates the clinician account service: creation, listing, update, revocation, deletion and revocation notices.
    Responsibility: Ensures accounts are created with a hashed password, updated partially, protected when revoked or administrators, deleted only after revocation, stripped of all their refresh tokens on revocation, and announced to the registered callback exactly once.
    Independence: Isolated service-level tests using an in-memory SQLite database and mocked time, without external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import timedelta

# Third-party testing imports
import pytest

# Business layer
from business.security import verify_password
from business.time_utils import ensure_utc

# Data layer
from data.enums import UserRole
from data.models import RefreshToken

# Application exceptions
from exceptions import (
    AccountRevokedError,
    AccountNotRevokedError,
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidTokenError,
    UserNotFoundError,
)

#endregion

#region Clinician Creation Tests

def test_create_stores_an_active_clinician_with_a_hashed_password(clinician, password):
    """Verify that a created account is an active clinician whose password is stored only as a verifiable hash."""
    assert clinician.role is UserRole.CLINICIAN
    assert clinician.is_active is True
    assert clinician.revoked_at is None
    assert clinician.password_hash != password
    assert verify_password(password, clinician.password_hash)


def test_create_normalises_the_email(clinician_service, password):
    """Verify that the email is trimmed and lowercased when the account is created."""
    created = clinician_service.create("  Bianchi@Example.COM ", "Anna Bianchi", password)

    assert created.email == "bianchi@example.com"


def test_create_rejects_a_duplicate_email(
    clinician_service, clinician, clinician_email, password
):
    """Verify that an already registered email cannot be used again, ignoring case."""
    with pytest.raises(DuplicateEmailError):
        clinician_service.create(clinician_email.upper(), "Another Rossi", password)

#endregion

#region Clinician Listing Tests

def test_list_returns_only_clinicians_ordered_by_name(clinician_service, admin, password):
    """Verify that the list excludes administrators and sorts clinicians by full name."""
    clinician_service.create("b@example.com", "Bianchi", password)
    clinician_service.create("a@example.com", "Alberti", password)

    result = clinician_service.list_clinicians()

    assert [account.full_name for account in result] == ["Alberti", "Bianchi"]


def test_list_includes_revoked_clinicians(clinician_service, clinician):
    """Verify that revoked clinicians stay visible to administrators."""
    clinician_service.revoke(clinician.user_id)

    assert clinician_service.list_clinicians() == [clinician]

#endregion

#region Clinician Update Tests

def test_update_changes_all_the_given_fields(
    clinician_service, clinician, password, new_password
):
    """Verify that email, name and password can be changed together.

        The new password must verify while the old one must not.
    """
    updated = clinician_service.update(
        clinician.user_id,
        email="New.Rossi@Example.com",
        full_name="Mario Rossi Jr",
        password=new_password,
    )

    assert updated.email == "new.rossi@example.com"
    assert updated.full_name == "Mario Rossi Jr"
    assert verify_password(new_password, updated.password_hash)
    assert not verify_password(password, updated.password_hash)


def test_update_leaves_omitted_fields_untouched(
    clinician_service, clinician, clinician_email, password
):
    """Verify that fields that are not provided keep their current value."""
    updated = clinician_service.update(clinician.user_id, full_name="Mario R.")

    assert updated.full_name == "Mario R."
    assert updated.email == clinician_email
    assert verify_password(password, updated.password_hash)

def test_update_without_fields_changes_nothing(
    clinician_service, clinician, clinician_email, password
):
    """Verify that an update that provides no field leaves the account untouched."""
    updated = clinician_service.update(clinician.user_id)

    assert updated.email == clinician_email
    assert updated.full_name == "Mario Rossi"
    assert verify_password(password, updated.password_hash)


def test_update_can_change_only_the_password(
    clinician_service, clinician, clinician_email, password, new_password
):
    """Verify that a password-only update replaces the hash and leaves email and name alone."""
    updated = clinician_service.update(clinician.user_id, password=new_password)

    assert verify_password(new_password, updated.password_hash)
    assert not verify_password(password, updated.password_hash)
    assert updated.email == clinician_email
    assert updated.full_name == "Mario Rossi"

def test_update_rejects_an_email_used_by_another_user(
    clinician_service, clinician, password
):
    """Verify that a duplicate email is reported before any other field is modified."""
    clinician_service.create("bianchi@example.com", "Bianchi", password)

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

def test_revoke_disables_the_account_and_stores_the_time(clinician_service, clinician, now):
    """Verify that revoking a clinician disables the account and records the clock's time."""
    clinician_service.revoke(clinician.user_id)

    assert clinician.is_active is False
    assert ensure_utc(clinician.revoked_at) == now


def test_revoke_deletes_all_the_refresh_tokens_of_the_user(
    clinician_service, repository, refresh_repository, build_user, clinician, now
):
    """Verify that every refresh token of the revoked clinician is deleted.

        The token of another user must stay untouched.
    """
    other = repository.add(build_user(email="other@example.com", full_name="Other"))
    expires = now + timedelta(days=7)
    for token_hash, owner in (("a" * 64, clinician), ("b" * 64, clinician), ("c" * 64, other)):
        refresh_repository.add(
            RefreshToken(user_id=owner.user_id, token_hash=token_hash, expires_at=expires)
        )

    clinician_service.revoke(clinician.user_id)

    assert refresh_repository.get_by_hash("a" * 64) is None
    assert refresh_repository.get_by_hash("b" * 64) is None
    assert refresh_repository.get_by_hash("c" * 64) is not None


def test_revoke_twice_keeps_the_first_revocation_time(
    clinician_service, clock, clinician, now
):
    """Verify that revoking an already revoked account keeps the original revocation time."""
    clinician_service.revoke(clinician.user_id)
    clock.return_value = now + timedelta(days=5)

    clinician_service.revoke(clinician.user_id)

    assert ensure_utc(clinician.revoked_at) == now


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
    service, clinician_service, clinician, clinician_email, password
):
    """Verify that revocation closes both the login and the refresh of an existing session."""
    session_tokens = service.login(clinician_email, password)

    clinician_service.revoke(clinician.user_id)

    with pytest.raises(InvalidCredentialsError):
        service.login(clinician_email, password)
    with pytest.raises(InvalidTokenError):
        service.refresh(session_tokens.refresh_token)

#endregion

#region Clinician Deletion Tests

def test_delete_removes_a_revoked_clinician(clinician_service, repository, clinician):
    """Verify that a revoked clinician is permanently removed from the database."""
    user_id = clinician.user_id
    clinician_service.revoke(user_id)

    clinician_service.delete(user_id)

    assert repository.get_by_id(user_id) is None


def test_delete_removes_the_refresh_tokens_of_the_user(
    clinician_service, repository, refresh_repository, build_user, clinician, now
):
    """Verify that every refresh token left to the deleted clinician is removed.

        The tokens are added after the revocation to simulate leftovers, so the
        deletion itself must remove them. The token of another user must stay untouched.
    """
    other = repository.add(build_user(email="other@example.com", full_name="Other"))
    clinician_service.revoke(clinician.user_id)
    expires = now + timedelta(days=7)
    for token_hash, owner in (("a" * 64, clinician), ("b" * 64, clinician), ("c" * 64, other)):
        refresh_repository.add(
            RefreshToken(user_id=owner.user_id, token_hash=token_hash, expires_at=expires)
        )

    clinician_service.delete(clinician.user_id)

    assert refresh_repository.get_by_hash("a" * 64) is None
    assert refresh_repository.get_by_hash("b" * 64) is None
    assert refresh_repository.get_by_hash("c" * 64) is not None


def test_delete_rejects_a_clinician_that_is_not_revoked(
    clinician_service, repository, refresh_repository, clinician, now
):
    """Verify that an active clinician cannot be deleted and nothing is removed."""
    refresh_repository.add(
        RefreshToken(
            user_id=clinician.user_id,
            token_hash="a" * 64,
            expires_at=now + timedelta(days=7),
        )
    )

    with pytest.raises(AccountNotRevokedError):
        clinician_service.delete(clinician.user_id)

    assert repository.get_by_id(clinician.user_id) is not None
    assert refresh_repository.get_by_hash("a" * 64) is not None


def test_delete_raises_for_an_unknown_user(clinician_service):
    """Verify that deleting a nonexistent account is reported as not found."""
    with pytest.raises(UserNotFoundError):
        clinician_service.delete(uuid.uuid4())


def test_delete_raises_for_an_administrator(clinician_service, repository, admin):
    """Verify that an administrator can never be deleted through the clinician operations."""
    with pytest.raises(UserNotFoundError):
        clinician_service.delete(admin.user_id)

    assert repository.get_by_id(admin.user_id) is not None


def test_delete_does_not_notify(notifying_service, on_revoked, clinician):
    """Verify that deleting an already revoked account does not repeat the revocation notice."""
    notifying_service.revoke(clinician.user_id)
    on_revoked.reset_mock()

    notifying_service.delete(clinician.user_id)

    on_revoked.assert_not_called()

#endregion

#region Revocation Notice Tests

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
    notifying_service, on_revoked, repository, clinician, now
):
    """Verify that the gateway is told only once the revocation is already persisted."""
    seen = []
    on_revoked.side_effect = lambda user_id: seen.append(
        repository.get_by_id(user_id).revoked_at
    )

    notifying_service.revoke(clinician.user_id)

    assert len(seen) == 1
    assert ensure_utc(seen[0]) == now

#endregion