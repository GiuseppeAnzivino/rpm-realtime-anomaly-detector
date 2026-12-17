"""TEST SUITE (UNIT TESTS)
    Description: Tests of the declarative base and of the registration of the models.
    Responsibility: Verifies that Base is a SQLAlchemy declarative base and that importing the package registers every table.
    Independence: No database needed, only the metadata is inspected.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from sqlalchemy.orm import DeclarativeBase

# Data layer
from data.models import Base

#endregion

#region Base Tests

def test_base_is_a_declarative_base():
    """Verify that the models can inherit from Base."""
    assert issubclass(Base, DeclarativeBase)


def test_all_models_are_registered_in_the_metadata():
    """Verify that creating the schema from Base builds every table."""
    assert "dataset_catalog_records" in Base.metadata.tables
    assert set(Base.metadata.tables) == {
        "patients",
        "patient_assignments",
        "patient_signals",
        "dataset_catalog_records",
    }

#endregion