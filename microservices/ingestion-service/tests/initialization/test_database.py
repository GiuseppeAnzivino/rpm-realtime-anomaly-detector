"""TEST SUITE (UNIT TESTS)
    Description: Tests of the database initialization.
    Responsibility: Verifies that the session factory creates the tables and keeps objects readable after a commit.
    Independence: SQLite in memory.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from sqlalchemy import text

# Initialization
from initialization.database import create_session_factory

#endregion

#region Session Factory Tests

def test_create_session_factory_creates_the_tables():
    """Verify that the tables of the models exist after creating the factory."""
    factory = create_session_factory("sqlite://")

    with factory() as session:
        assert session.execute(text("SELECT count(*) FROM patients")).scalar() == 0


def test_sessions_do_not_expire_on_commit():
    """Verify that objects stay readable after a commit."""
    factory = create_session_factory("sqlite://")

    assert factory.kw["expire_on_commit"] is False

#endregion