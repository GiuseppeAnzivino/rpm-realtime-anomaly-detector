"""TEST SUITE (SHARED FIXTURES)
    Description: Provides the pytest fixtures shared by the Auth-Service test suite.
    Responsibility: Supplies an isolated in-memory database session to every test that needs persistence.
    Independence: Uses an in-memory SQLite database, without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party testing and ORM imports
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Internal application import
from data.enums import UserRole
from data.models import Base, User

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

#endregion