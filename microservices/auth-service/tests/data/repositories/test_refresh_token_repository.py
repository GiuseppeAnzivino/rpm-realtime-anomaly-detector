"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for validating the RefreshTokenRepository implementation of the Auth-Service microservice.
    Responsibility: Verifies refresh token creation, lookup by hash, atomic revocation of a single token and revocation of all the open tokens of a user.
    Independence: Uses pytest, SQLAlchemy, and an isolated in-memory SQLite database to test repository operations without requiring an external database instance or other application services.
"""
from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import uuid
from datetime import datetime, timedelta, timezone

# Third-party testing and ORM imports
import pytest
from sqlalchemy.exc import IntegrityError

# Internal application import
from data.models import RefreshToken

#endregion

#region Test Configuration

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
TOKEN_HASH = "a" * 64

#endregion

#region Test Fixtures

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

#endregion

#region Refresh Token Creation Tests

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

#endregion

#region Refresh Token Retrieval Tests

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

#region Refresh Token Bulk Revocation Tests

def test_revoke_all_for_user_revokes_only_that_users_open_tokens(
    repository, refresh_repository, build_user, created_user
):
    """
        Verify that only the unrevoked tokens of the given user are revoked.

        Args:
            repository: The repository used to create a second user.
            refresh_repository: The repository used to revoke and inspect the tokens.
            build_user: The partially configured User constructor.
            created_user: The user whose tokens are revoked.

        Asserts:
            Two open tokens are revoked, the already revoked one is left untouched
            and the token of the other user stays open.
    """
    other = repository.add(build_user(email="other@example.com"))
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

#region Refresh Token Deletion Tests

def test_delete_all_for_user_removes_every_token_of_that_user_only(
    refresh_repository, repository, build_user, created_user, now
):
    """Verify that open and revoked tokens of the user are deleted while other users' tokens stay."""
    other = repository.add(build_user(email="other@example.com"))
    expires = now + timedelta(days=7)
    refresh_repository.add(
        RefreshToken(user_id=created_user.user_id, token_hash="a" * 64, expires_at=expires)
    )
    refresh_repository.add(
        RefreshToken(
            user_id=created_user.user_id,
            token_hash="b" * 64,
            expires_at=expires,
            revoked_at=now,
        )
    )
    refresh_repository.add(
        RefreshToken(user_id=other.user_id, token_hash="c" * 64, expires_at=expires)
    )

    deleted = refresh_repository.delete_all_for_user(created_user.user_id)

    assert deleted == 2
    assert refresh_repository.get_by_hash("a" * 64) is None
    assert refresh_repository.get_by_hash("b" * 64) is None
    assert refresh_repository.get_by_hash("c" * 64) is not None


def test_delete_all_for_user_returns_zero_without_tokens(refresh_repository, created_user):
    """Verify that deleting the tokens of a user who has none deletes nothing."""
    assert refresh_repository.delete_all_for_user(created_user.user_id) == 0

#endregion
