"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for the RefreshToken ORM model of the Auth-Service microservice.
    Responsibility: Verifies automatic column defaults, token hash uniqueness, mandatory fields, the revocation time and the storage of the owning user reference.
    Independence: Uses pytest and the shared in-memory SQLite session, without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library imports
import uuid
from datetime import datetime, timedelta, timezone

# Third-party testing and ORM imports
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy import delete, func, select


# Internal application import
from data.enums import UserRole
from data.models import RefreshToken, User

#endregion

#region Default Value Tests

def test_refresh_token_defaults_are_applied_on_persist(session, user):
    """
    Verify that column defaults are applied when a refresh token is persisted.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.
        user: The persisted user owning the token.

    Asserts:
        The token has a generated UUID, a creation time and no revocation time.
    """
    token = RefreshToken(
        user_id=user.user_id,
        token_hash="a" * 64,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    session.add(token)
    session.commit()

    stored = session.get(RefreshToken, token.token_id)

    assert isinstance(stored.token_id, uuid.UUID)
    assert isinstance(stored.created_at, datetime)
    assert stored.revoked_at is None
    assert stored.user_id == user.user_id

#endregion

#region Constraint Tests

def test_refresh_token_hash_is_unique(session, user):
    """
    Verify that two tokens cannot share the same hash.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.
        user: The persisted user owning the tokens.

    Asserts:
        Committing a duplicate hash raises IntegrityError.
    """
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    session.add(RefreshToken(user_id=user.user_id, token_hash="b" * 64, expires_at=expires_at))
    session.commit()
    session.add(RefreshToken(user_id=user.user_id, token_hash="b" * 64, expires_at=expires_at))

    with pytest.raises(IntegrityError):
        session.commit()


def test_refresh_token_expiration_is_required(session, user):
    """
    Verify that a token without an expiration time is rejected.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.
        user: The persisted user owning the token.

    Asserts:
        Committing a token without expires_at raises IntegrityError.
    """
    session.add(RefreshToken(user_id=user.user_id, token_hash="c" * 64))

    with pytest.raises(IntegrityError):
        session.commit()


def test_refresh_token_owner_is_required(session):
    """
    Verify that a token without an owning user is rejected.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        Committing a token without user_id raises IntegrityError.
    """
    session.add(
        RefreshToken(
            token_hash="d" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
    )

    with pytest.raises(IntegrityError):
        session.commit()

#endregion

#region Revocation Tests

def test_refresh_token_revoked_at_is_persisted(session, user):
    """
    Verify that the revocation time of a token is stored.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.
        user: The persisted user owning the token.

    Asserts:
        The stored token has the revocation time that was set.
        SQLite returns naive datetimes, so the comparison ignores the time zone.
    """
    revoked_at = datetime(2026, 11, 29, 10, 0, 0)
    token = RefreshToken(
        user_id=user.user_id,
        token_hash="e" * 64,
        expires_at=datetime(2026, 12, 29, 10, 0, 0),
        revoked_at=revoked_at,
    )
    session.add(token)
    session.commit()

    stored = session.get(RefreshToken, token.token_id)

    assert stored.revoked_at.replace(tzinfo=None) == revoked_at

#endregion

#region Deletion Tests

def test_refresh_tokens_are_deleted_with_their_user(
    foreign_key_session, clinician_email, now
):
    """Verify that deleting a user also deletes its refresh tokens through the foreign key cascade."""
    user = User(
        email=clinician_email,
        password_hash="not-a-real-hash",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    foreign_key_session.add(user)
    foreign_key_session.commit()
    foreign_key_session.add(
        RefreshToken(
            user_id=user.user_id,
            token_hash="a" * 64,
            expires_at=now + timedelta(days=7),
        )
    )
    foreign_key_session.commit()

    foreign_key_session.execute(delete(User).where(User.user_id == user.user_id))
    foreign_key_session.commit()

    remaining = foreign_key_session.scalar(
        select(func.count()).select_from(RefreshToken)
    )
    assert remaining == 0
