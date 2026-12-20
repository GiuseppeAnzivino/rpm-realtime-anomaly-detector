"""TEST SUITE (UNIT TESTS)
    Description: Tests of the declarative base for SQLAlchemy models.
    Responsibility: Verifies inheritance, shared metadata collection and schema creation/cleanup isolation.
    Independence: SQLite in memory, no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

#region Import

# Third party
from sqlalchemy import Column, Integer, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Data layer
from data.models.base import Base

#endregion

#region Base Metadata Tests

def test_base_inherits_from_sqlalchemy_declarative_base():
    """Verify that Base subclasses SQLAlchemy's DeclarativeBase."""
    assert issubclass(Base, DeclarativeBase)


def test_base_provides_metadata_collection():
    """Verify that Base exposes a valid MetaData instance for model registration."""
    assert isinstance(Base.metadata, MetaData)


def test_subclasses_register_tables_on_shared_metadata():
    """Verify that models inheriting from Base register on Base.metadata and stay isolated."""
    table_name = "_pytest_base_probe_table"

    class _ProbeModel(Base):
        __tablename__ = table_name
        id: Mapped[int] = mapped_column(Integer, primary_key=True)

    engine = create_engine("sqlite://")
    try:
        assert table_name in Base.metadata.tables
        Base.metadata.create_all(engine, tables=[Base.metadata.tables[table_name]])
        Base.metadata.drop_all(engine, tables=[Base.metadata.tables[table_name]])
    finally:
        # Remove the synthetic mapping so later tests see the real schema untouched
        Base.metadata.remove(Base.metadata.tables[table_name])
        engine.dispose()


def test_base_metadata_creates_and_drops_schema_idempotently():
    """Verify that create_all and drop_all can run repeatedly on an in-memory database."""
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        Base.metadata.create_all(engine)
        Base.metadata.drop_all(engine)
        Base.metadata.drop_all(engine)
    finally:
        engine.dispose()

#endregion