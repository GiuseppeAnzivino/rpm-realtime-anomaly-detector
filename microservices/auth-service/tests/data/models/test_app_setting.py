"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for the AppSetting ORM model of the Auth-Service microservice.
    Responsibility: Verifies persistence of runtime settings, key uniqueness and the mandatory value.
    Independence: Uses pytest and the shared in-memory SQLite session, without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party testing and ORM imports
import pytest
from sqlalchemy.exc import IntegrityError

# Internal application import
from data.models import AppSetting

#endregion

#region Data Persistence Test

def test_app_setting_is_persisted(session):
    """
        Verify that a runtime setting can be stored and read back as text.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Asserts:
            The stored setting keeps its value.
    """
    session.add(AppSetting(key="revoked_retention_days", value="30"))
    session.commit()

    assert session.get(AppSetting, "revoked_retention_days").value == "30"

#endregion

#region Key-Value Test

def test_app_setting_key_is_unique(session):
    """
        Verify that two settings cannot share the same key.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Asserts:
            Committing a duplicate key raises IntegrityError.
    """
    session.add(AppSetting(key="same", value="1"))
    session.commit()
    session.add(AppSetting(key="same", value="2"))

    with pytest.raises(IntegrityError):
        session.commit()


def test_app_setting_value_is_required(session):
    """
        Verify that a setting without a value is rejected.

        Args:
            session: The SQLAlchemy session connected to the in-memory test database.

        Asserts:
            Committing a setting with no value raises IntegrityError because
            the value column is non-nullable.
    """
    session.add(AppSetting(key="empty"))

    with pytest.raises(IntegrityError):
        session.commit()


#endregion
