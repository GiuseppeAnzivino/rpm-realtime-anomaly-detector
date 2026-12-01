"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for validating the SettingsRepository implementation of the Auth-Service microservice.
    Responsibility: Verifies creation, retrieval, replacement and removal of runtime settings stored as key/value text.
    Independence: Uses pytest, SQLAlchemy, and an isolated in-memory SQLite database to test repository operations without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party ORM import
from sqlalchemy import func, select

# Internal application import
from data.models import AppSetting

#endregion

#region Settings Repository Creation Tests

def test_setting_is_none_when_not_set(settings_repository):
    """
        Verify that reading an unknown setting returns None.

        Args:
            settings_repository: The repository used to read the setting.

        Asserts:
            The lookup returns None.
    """
    assert settings_repository.get("missing") is None


def test_setting_can_be_created_and_read(settings_repository):
    """
        Verify that a new setting is stored and read back.

        Args:
            settings_repository: The repository used to store the setting.

        Asserts:
            The stored value is returned.
    """
    settings_repository.set("revoked_retention_days", "30")

    assert settings_repository.get("revoked_retention_days") == "30"

#endregion

#region Settings Repository Replace Tests

def test_setting_set_replaces_an_existing_value(settings_repository, session):
    """
        Verify that setting an existing key overwrites it without creating a duplicate.

        Args:
            settings_repository: The repository used to store the setting.
            session: The SQLAlchemy session used to inspect database contents.

        Asserts:
            The new value is returned and only one row exists.
    """
    settings_repository.set("k", "1")

    settings_repository.set("k", "2")

    assert settings_repository.get("k") == "2"
    assert session.scalar(select(func.count()).select_from(AppSetting)) == 1

#endregion

#region Settings Repository Delete Tests

def test_setting_delete_removes_it(settings_repository):
    """
        Verify that a deleted setting is no longer returned.

        Args:
            settings_repository: The repository used to store and delete the setting.

        Asserts:
            The lookup returns None after the deletion.
    """
    settings_repository.set("k", "1")

    settings_repository.delete("k")

    assert settings_repository.get("k") is None


def test_setting_delete_of_a_missing_key_is_not_an_error(settings_repository):
    """
        Verify that deleting an unknown key does nothing.

        Args:
            settings_repository: The repository used to delete the setting.

        Asserts:
            No exception is raised.
    """
    settings_repository.delete("missing")

#endregion
