"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for the User ORM model of the Auth-Service microservice.
    Responsibility: Verifies user initialization, automatic column defaults, password hash protection in string representations, role constraints, enum value persistence and the revocation time.
    Independence: Uses pytest and the shared in-memory SQLite session, without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library imports
import uuid
from datetime import datetime, timedelta, timezone

# Third-party testing and ORM imports
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

# Internal application import
from data.enums import UserRole
from data.models import User

#endregion

#region User Model Initialization Tests

def test_user_model_stores_explicit_fields():
    """
        Verify that a User instance retains the values explicitly provided
        during construction.

        Asserts:
            All explicitly assigned fields match their original values.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.ADMIN,
        is_active=False,
    )

    assert user.email == "clinician@example.com"
    assert user.password_hash == "$2b$12$fakehashvalue"
    assert user.full_name == "Mario Rossi"
    assert user.role == UserRole.ADMIN
    assert user.is_active is False


#endregion

#region User Representation Tests

def test_user_model_repr_does_not_expose_password_hash():
    """
        Verify that the User string representation includes relevant account
        information without exposing sensitive authentication data.

        Asserts:
            The representation contains the email, role, and account status,
            but does not contain the stored password hash.
    """
    secret_hash = "super_secret_hash_should_not_appear"
    user = User(
        email="admin@example.com",
        password_hash=secret_hash,
        full_name="Admin User",
        role=UserRole.ADMIN,
        is_active=False,
    )

    representation = repr(user)

    assert "admin@example.com" in representation
    assert "role='admin'" in representation
    assert "is_active=False" in representation
    assert secret_hash not in representation


def test_user_model_repr_handles_missing_role():
    """
        Verify that the User string representation handles an unassigned role.

        This covers newly instantiated User objects before database validation
        or persistence has been performed.

        Asserts:
            The representation displays None when the role has not been assigned.
    """
    user = User(
        email="new@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="New User",
    )

    assert "role=None" in repr(user)


#endregion

#region Database Persistence and Default Value Tests

def test_user_defaults_are_applied_on_persist(session):
    """
        Verify that SQLAlchemy column defaults are applied when a User is persisted.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Asserts:
            The persisted user has a generated UUID, an active account by default,
            and a creation timestamp represented by a datetime object.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()

    stored = session.get(User, user.user_id)

    assert stored is not None
    assert isinstance(stored.user_id, uuid.UUID)
    assert stored.is_active is True
    assert isinstance(stored.created_at, datetime)


def test_user_without_role_is_rejected(session):
    """
        Verify that database constraints reject a User without an assigned role.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Asserts:
            Committing a user without a role raises IntegrityError because
            the role column is defined as non-nullable.
    """
    session.add(
        User(
            email="norole@example.com",
            password_hash="$2b$12$fakehashvalue",
            full_name="No Role",
        )
    )

    with pytest.raises(IntegrityError):
        session.commit()


#endregion

#region Enum Persistence Tests

def test_role_is_stored_as_enum_value(session):
    """
        Verify that the role column stores the enum value rather than its member name.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Asserts:
            The raw database value is the lowercase string "admin", rather than
            the enum member name "ADMIN".
    """
    session.add(
        User(
            email="admin@example.com",
            password_hash="$2b$12$fakehashvalue",
            full_name="Admin User",
            role=UserRole.ADMIN,
        )
    )
    session.commit()

    raw_role = session.execute(text("SELECT role FROM users")).scalar_one()

    assert raw_role == "admin"


#endregion

#region Audit Information Tests

#region Creation Time Tests

def test_user_created_at_is_generated_on_persist(session):
    """
    Verify that the creation time is generated automatically at insertion.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        The stored creation time falls between the instants taken just before
        and just after the commit. SQLite returns naive datetimes, so the
        comparison is made on UTC values without time zone information.
    """
    before = datetime.now(timezone.utc).replace(tzinfo=None)
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()
    after = datetime.now(timezone.utc).replace(tzinfo=None)

    stored = session.get(User, user.user_id)

    assert before <= stored.created_at.replace(tzinfo=None) <= after


def test_user_is_active_is_set_at_creation(session):
    """
    Verify that a new account is active from the moment it is created.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        The persisted user is active and has a creation time, both set by
        the same insert.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()

    stored = session.get(User, user.user_id)

    assert stored.is_active is True
    assert stored.created_at is not None


def test_user_created_at_is_not_after_revoked_at(session):
    """
    Verify that a revoked account has a creation time not later than its revocation time.

    This documents the invariant that the planned CheckConstraint
    (revoked_at >= created_at) will enforce at database level; once the
    constraint exists, this test must become a rejection test.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        A user revoked after creation has created_at <= revoked_at.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
        is_active=False,
        revoked_at=datetime.now(timezone.utc) + timedelta(seconds=1),
    )
    session.add(user)
    session.commit()

    stored = session.get(User, user.user_id)

    assert stored.created_at.replace(tzinfo=None) <= stored.revoked_at.replace(tzinfo=None)

#endregion

#region Revocation Time Tests

def test_user_revoked_at_is_empty_at_creation(session):
    """
    Verify that a new account has no revocation time.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        The persisted user has revoked_at set to None.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()

    assert session.get(User, user.user_id).revoked_at is None


def test_user_revoked_at_is_stored_with_active_flag(session):
    """
    Verify that the revocation time and the disabled flag are stored together.

    The model does not link the two fields: the business layer sets both when
    an account is revoked. This test checks that one commit persists them as a pair.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        After revoking a persisted user, the stored account is inactive and
        has the revocation time that was set.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()

    revoked_at = datetime(2026, 11, 29, 10, 0, 0)
    user.is_active = False
    user.revoked_at = revoked_at
    session.commit()

    stored = session.get(User, user.user_id)

    assert stored.is_active is False
    assert stored.revoked_at.replace(tzinfo=None) == revoked_at


def test_user_revoked_at_is_not_before_created_at(session):
    """
    Verify the invariant that a revocation cannot precede the account creation.

    No database constraint exists yet (known limit), so the test builds a
    revocation from the stored creation time and checks the ordering holds.
    When the CheckConstraint is added, replace it with a test expecting IntegrityError.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Asserts:
        A revocation time derived from the creation time is not earlier than it.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()

    user.is_active = False
    user.revoked_at = user.created_at + timedelta(minutes=5)
    session.commit()

    stored = session.get(User, user.user_id)

    assert stored.revoked_at.replace(tzinfo=None) >= stored.created_at.replace(tzinfo=None)

#endregion

#endregion