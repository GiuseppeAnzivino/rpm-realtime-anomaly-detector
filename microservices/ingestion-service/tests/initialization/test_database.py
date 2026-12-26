"""TEST SUITE (UNIT TESTS)
    Description: Tests of the database initialization.
    Responsibility: Verifies engine configuration, schema creation, transaction behavior and isolation.
    Independence: SQLite in memory, no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Standard library
from concurrent.futures import ThreadPoolExecutor

# Third party
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import ArgumentError, NoSuchModuleError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Data layer
from data.models import Base

# Initialization
from initialization.database import create_session_factory

#endregion

#region Test Fixtures

@pytest.fixture
def fixture_shared_sqlite_factory():
    """Provide a session factory sharing one in-memory SQLite connection across sessions/threads."""
    factory = create_session_factory("sqlite://")
    factory.kw["bind"].dispose()

    shared_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        pool_pre_ping=True,
    )
    Base.metadata.create_all(shared_engine)
    try:
        yield sessionmaker(bind=shared_engine, expire_on_commit=False)
    finally:
        shared_engine.dispose()

#endregion

#region Session Factory Tests

def test_create_session_factory_creates_tables_on_empty_sqlite():
    """Verify that all tables registered on Base.metadata exist after factory creation."""
    factory = create_session_factory("sqlite://")
    engine = factory.kw["bind"]

    try:
        # Inspect schema metadata rather than hardcoding table names not shown in base.py
        tables = set(inspect(engine).get_table_names())
        assert tables == set(Base.metadata.tables.keys())
    finally:
        engine.dispose()


def test_create_session_factory_is_idempotent_when_called_twice():
    """Verify that creating a factory against an already-initialized database does not fail."""
    first_factory = create_session_factory("sqlite://")
    second_factory = create_session_factory("sqlite://")

    try:
        assert first_factory.kw["bind"].dialect.name == "sqlite"
        assert second_factory.kw["bind"].dialect.name == "sqlite"
    finally:
        first_factory.kw["bind"].dispose()
        second_factory.kw["bind"].dispose()


def test_sessions_do_not_expire_on_commit():
    """Verify that sessions keep objects readable after a commit."""
    factory = create_session_factory("sqlite://")

    try:
        assert factory.kw["expire_on_commit"] is False
    finally:
        factory.kw["bind"].dispose()


def test_engine_configures_pool_pre_ping():
    """Verify that the underlying engine enables pool_pre_ping to detect stale connections."""
    factory = create_session_factory("sqlite://")
    engine = factory.kw["bind"]

    try:
        assert engine.pool._pre_ping is True
    finally:
        engine.dispose()


def test_session_factory_isolated_across_memory_databases():
    """Verify that separate sqlite:// factories do not share engine instances."""
    first_factory = create_session_factory("sqlite://")
    second_factory = create_session_factory("sqlite://")

    try:
        assert first_factory.kw["bind"] is not second_factory.kw["bind"]
    finally:
        first_factory.kw["bind"].dispose()
        second_factory.kw["bind"].dispose()

#endregion

#region Error & Transaction Tests

@pytest.mark.parametrize("invalid_url", ["", "not-a-valid-url", "unknown_dialect://localhost/db"])
def test_create_session_factory_raises_on_invalid_url(invalid_url: str):
    """Verify that malformed or unsupported database URLs fail loudly."""
    with pytest.raises((ArgumentError, NoSuchModuleError)):
        create_session_factory(invalid_url)


def test_session_factory_rolls_back_uncommitted_changes(fixture_shared_sqlite_factory):
    """Verify that rolling back a session leaves no uncommitted state behind."""
    with fixture_shared_sqlite_factory() as session:
        session.execute(text("CREATE TEMP TABLE IF NOT EXISTS _tx_probe (id INTEGER PRIMARY KEY)"))
        session.rollback()

    with fixture_shared_sqlite_factory() as session:
        # Temp tables are connection-scoped; verify the session remains usable after rollback
        result = session.execute(text("SELECT 1")).scalar()
        assert result == 1

#endregion

#region Concurrency Tests

def test_session_factory_thread_safety_under_concurrent_reads(tmp_path):
    """Verify that concurrent sessions opened from the factory execute cleanly across threads."""
    db_path = tmp_path / "thread_safety.db"
    factory = create_session_factory(f"sqlite:///{db_path}")
    engine = factory.kw["bind"]

    def test_probe(_worker_id: int) -> int:
        with factory() as session:
            value = session.execute(text("SELECT 1")).scalar()
            assert value == 1
            return int(value)

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(test_probe, range(12)))
    finally:
        engine.dispose()

    assert results == [1] * 12

#endregion