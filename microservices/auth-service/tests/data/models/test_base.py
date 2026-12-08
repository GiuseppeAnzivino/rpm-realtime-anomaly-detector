"""TEST SUITE (UNIT TESTS)
    Description: Tests of the declarative base shared by the ORM models of the data layer.
    Responsibility: Verifies that the base provides one shared metadata registry, defines no table of its own and collects every model.
    Independence: Uses a throwaway in-memory SQLite engine, no fixtures needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from sqlalchemy import MetaData, create_engine, inspect
from sqlalchemy.orm import DeclarativeBase

# Data layer
from data.models import AppSetting, RefreshToken, User
from data.models.base import Base

#endregion

#region Base Structure Tests

def test_base_is_a_declarative_base():
    """Verify that the base derives from the SQLAlchemy declarative base."""
    assert issubclass(Base, DeclarativeBase)


def test_base_provides_a_metadata_registry():
    """Verify that the base exposes a metadata registry for the table mappings."""
    assert isinstance(Base.metadata, MetaData)


def test_base_defines_no_table_of_its_own():
    """Verify that the base is not mapped to any table, so it can only be extended."""
    assert not hasattr(Base, "__table__")

#endregion

#region Model Registration Tests

def test_every_model_shares_the_base_metadata():
    """Verify that all the models register their table in the same metadata."""
    for model in (User, RefreshToken, AppSetting):
        assert model.metadata is Base.metadata


def test_metadata_contains_exactly_the_service_tables():
    """Verify that the registry holds the three tables of the service and nothing else."""
    assert set(Base.metadata.tables) == {"users", "refresh_tokens", "app_settings"}


def test_metadata_creates_the_schema():
    """Verify that the shared metadata is enough to create the whole schema."""
    engine = create_engine("sqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)

        assert set(inspect(engine).get_table_names()) == {
            "users",
            "refresh_tokens",
            "app_settings",
        }
    finally:
        engine.dispose()

#endregion