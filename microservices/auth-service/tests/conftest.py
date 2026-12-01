"""TEST SUITE (SHARED FIXTURES)
    Description: Provides the pytest fixtures shared by the Auth-Service test suite.
    Responsibility: Supplies an isolated in-memory database session, user fixtures and repository instances to every test that needs persistence.
    Independence: Uses an in-memory SQLite database, without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from functools import partial

# Third-party testing and ORM imports
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Internal application import
from data.enums import UserRole
from data.models import Base, User
from data.repositories import (
    RefreshTokenRepository,
    SettingsRepository,
    UserRepository,
)

#endregion

#region Sessions Fixtures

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
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()

#endregion

#region Repository Fixtures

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

#region User Fixtures

@pytest.fixture(name="user")
def fixture_user(session):
    """
    Provide a persisted user that can own refresh tokens.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Returns:
        User: A committed user account.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()
    return user

@pytest.fixture(name="make_user")
def fixture_make_user(session):
    """Provide a factory that persists a user with overridable fields."""
    def _make_user(**overrides):
        fields = {
            "email": "clinician@example.com",
            "password_hash": "$2b$12$fakehashvalue",
            "full_name": "Mario Rossi",
            "role": UserRole.CLINICIAN,
        }
        fields.update(overrides)
        user = User(**fields)
        session.add(user)
        session.commit()
        return user
    return _make_user

@pytest.fixture(name="build_user")
def fixture_build_user():
    """
    Provide a reusable User constructor with default test account attributes.

    Unlike the ``make_user`` factory, the returned users are not persisted:
    the tests hand them to the repository.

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
def fixture_created_user(repository, build_user):
    """
    Provide a user account already persisted through the repository.

    Args:
        repository: The repository used to create the test account.
        build_user: The partially configured User constructor.

    Returns:
        User: The persisted test user with generated fields populated.
    """
    return repository.add(build_user(email="rossi@example.com"))

#endregion