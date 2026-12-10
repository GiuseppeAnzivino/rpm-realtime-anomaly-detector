"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for validating the RefreshTokenRepository implementation of the Auth-Service microservice.
    Responsibility: Verifies refresh token creation, lookup by hash, atomic deletion of a single token, deletion of the expired tokens of a user and deletion of all the tokens of a user.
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
            The token has a valid UUID, belongs to the user and has a creation
            timestamp.
    """
    assert isinstance(stored_token.token_id, uuid.UUID)
    assert stored_token.user_id == created_user.user_id
    assert stored_token.created_at is not None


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

#region Refresh Token Deletion Tests

def test_delete_by_hash_removes_the_token_and_returns_true(refresh_repository, stored_token):
    """
        Verify that deleting an existing token removes it from the database.

        Args:
            refresh_repository: The repository used to delete the token.
            stored_token: The existing persisted token.

        Asserts:
            The operation returns True and the token can no longer be found.
    """
    deleted = refresh_repository.delete_by_hash(TOKEN_HASH)

    assert deleted is True
    assert refresh_repository.get_by_hash(TOKEN_HASH) is None


def test_delete_by_hash_twice_returns_false_the_second_time(refresh_repository, stored_token):
    """
        Verify that deleting an already deleted token changes nothing.

        Args:
            refresh_repository: The repository used to delete the token.
            stored_token: The existing persisted token.

        Asserts:
            The first call returns True and the second one returns False,
            which is how a concurrent request is detected.
    """
    first = refresh_repository.delete_by_hash(TOKEN_HASH)
    second = refresh_repository.delete_by_hash(TOKEN_HASH)

    assert first is True
    assert second is False


def test_delete_by_hash_unknown_hash_returns_false(refresh_repository):
    """
        Verify that deleting a token that does not exist is not an error.

        Args:
            refresh_repository: The repository used to perform the deletion.

        Asserts:
            The operation returns False and raises nothing.
    """
    assert refresh_repository.delete_by_hash("b" * 64) is False


def test_delete_by_hash_keeps_the_other_tokens(refresh_repository, created_user, stored_token):
    """
        Verify that deleting a token does not touch the other tokens.

        Args:
            refresh_repository: The repository used to delete the token.
            created_user: The user owning the tokens.
            stored_token: The existing persisted token.

        Asserts:
            A second token of the same user is still present after the first is deleted.
    """
    refresh_repository.add(
        RefreshToken(
            user_id=created_user.user_id,
            token_hash="b" * 64,
            expires_at=NOW + timedelta(days=7),
        )
    )

    refresh_repository.delete_by_hash(TOKEN_HASH)

    assert refresh_repository.get_by_hash("b" * 64) is not None

#endregion

#region Refresh Token Bulk Deletion Tests

def test_delete_all_for_user_removes_every_token_of_that_user_only(
    refresh_repository, repository, build_user, created_user
):
    """
        Verify that every token of the given user is deleted while the tokens
        of other users stay.

        Args:
            refresh_repository: The repository used to delete and inspect the tokens.
            repository: The repository used to create a second user.
            build_user: The partially configured User constructor.
            created_user: The user whose tokens are deleted.

        Asserts:
            Two tokens are deleted and the token of the other user is kept.
    """
    other = repository.add(build_user(email="other@example.com"))
    expires = NOW + timedelta(days=7)
    for token_hash, owner in (
        ("a" * 64, created_user),
        ("b" * 64, created_user),
        ("c" * 64, other),
    ):
        refresh_repository.add(
            RefreshToken(user_id=owner.user_id, token_hash=token_hash, expires_at=expires)
        )

    deleted = refresh_repository.delete_all_for_user(created_user.user_id)

    assert deleted == 2
    assert refresh_repository.get_by_hash("a" * 64) is None
    assert refresh_repository.get_by_hash("b" * 64) is None
    assert refresh_repository.get_by_hash("c" * 64) is not None


def test_delete_all_for_user_returns_zero_without_tokens(refresh_repository, created_user):
    """
        Verify that deleting the tokens of a user who has none deletes nothing.

        Args:
            refresh_repository: The repository used to delete the tokens.
            created_user: The existing persisted user, without tokens.

        Asserts:
            The operation returns zero.
    """
    assert refresh_repository.delete_all_for_user(created_user.user_id) == 0

#endregion

#region Expired Refresh Token Deletion Tests

def test_delete_expired_for_user_removes_only_the_expired_tokens(
    refresh_repository, created_user
):
    """
        Verify that only the expired tokens of the user are deleted.

        Args:
            refresh_repository: The repository used to delete and inspect the tokens.
            created_user: The user owning the tokens.

        Asserts:
            The token expired in the past and the one expiring exactly now are
            deleted, while the token that is still valid is kept.
    """
    for token_hash, expires_at in (
        ("a" * 64, NOW - timedelta(days=1)),
        ("b" * 64, NOW),
        ("c" * 64, NOW + timedelta(days=1)),
    ):
        refresh_repository.add(
            RefreshToken(
                user_id=created_user.user_id,
                token_hash=token_hash,
                expires_at=expires_at,
            )
        )

    deleted = refresh_repository.delete_expired_for_user(created_user.user_id, NOW)

    assert deleted == 2
    assert refresh_repository.get_by_hash("a" * 64) is None
    assert refresh_repository.get_by_hash("b" * 64) is None
    assert refresh_repository.get_by_hash("c" * 64) is not None


def test_delete_expired_for_user_ignores_the_tokens_of_other_users(
    refresh_repository, repository, build_user, created_user
):
    """
        Verify that expired tokens of other users are left untouched.

        Args:
            refresh_repository: The repository used to delete and inspect the tokens.
            repository: The repository used to create a second user.
            build_user: The partially configured User constructor.
            created_user: The user whose expired tokens are deleted.

        Asserts:
            The expired token of the other user is still present.
    """
    other = repository.add(build_user(email="other@example.com"))
    refresh_repository.add(
        RefreshToken(
            user_id=other.user_id,
            token_hash="d" * 64,
            expires_at=NOW - timedelta(days=1),
        )
    )

    deleted = refresh_repository.delete_expired_for_user(created_user.user_id, NOW)

    assert deleted == 0
    assert refresh_repository.get_by_hash("d" * 64) is not None


def test_delete_expired_for_user_returns_zero_without_expired_tokens(
    refresh_repository, created_user, stored_token
):
    """
        Verify that a user whose tokens are all still valid loses nothing.

        Args:
            refresh_repository: The repository used to delete the tokens.
            created_user: The user owning the token.
            stored_token: A token that expires in seven days.

        Asserts:
            The operation returns zero and the token is kept.
    """
    deleted = refresh_repository.delete_expired_for_user(created_user.user_id, NOW)

    assert deleted == 0
    assert refresh_repository.get_by_hash(TOKEN_HASH) is stored_token

#endregion