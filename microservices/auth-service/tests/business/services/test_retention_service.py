"""TEST SUITE (RETENTION SERVICE TESTS)
    Description: Validates the retention period of revoked accounts and the purge of the clinicians whose period has expired.
    Responsibility: Ensures the retention period is stored, replaced and disabled correctly, invalid values never enable a purge, and only revoked clinicians past the retention period are deleted together with their refresh tokens.
    Independence: Isolated service-level tests using an in-memory SQLite database and mocked time, without external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import timedelta

# Third-party testing imports
import pytest

# Business layer
from business.services.retention_service import RETENTION_SETTING_KEY

# Data layer
from data.models import RefreshToken

#endregion

#region Retention Period Tests

def test_retention_is_disabled_by_default(retention_service):
    """Verify that no retention period is configured until an administrator sets one."""
    assert retention_service.get_retention_days() is None


def test_set_retention_days_stores_the_value(retention_service):
    """Verify that a new retention period is returned and read back."""
    assert retention_service.set_retention_days(30) == 30
    assert retention_service.get_retention_days() == 30


def test_set_retention_days_replaces_the_previous_value(retention_service):
    """Verify that setting the retention period again overwrites the previous one."""
    retention_service.set_retention_days(30)

    retention_service.set_retention_days(60)

    assert retention_service.get_retention_days() == 60


def test_set_retention_days_to_none_disables_the_purge(
    retention_service, settings_repository
):
    """Verify that passing None disables the purge and removes the stored setting."""
    retention_service.set_retention_days(30)

    assert retention_service.set_retention_days(None) is None

    assert retention_service.get_retention_days() is None
    assert settings_repository.get(RETENTION_SETTING_KEY) is None


@pytest.mark.parametrize("days", [0, -5])
def test_set_retention_days_rejects_values_below_one(retention_service, days):
    """Verify that a period shorter than one day is rejected and nothing is stored."""
    with pytest.raises(ValueError):
        retention_service.set_retention_days(days)

    assert retention_service.get_retention_days() is None


@pytest.mark.parametrize("stored", ["abc", "", "0", "-3"])
def test_get_retention_days_treats_an_invalid_stored_value_as_disabled(
    retention_service, settings_repository, stored
):
    """Verify that a corrupted stored value disables the purge instead of raising or purging."""
    settings_repository.set(RETENTION_SETTING_KEY, stored)

    assert retention_service.get_retention_days() is None

#endregion

#region Purge Tests

def test_purge_does_nothing_when_retention_is_disabled(
    retention_service, clinician_service, clock, repository, clinician, clinician_email, now
):
    """Verify that nothing is deleted while the purge is disabled, however old the revocation is."""
    clinician_service.revoke(clinician.user_id)
    clock.return_value = now + timedelta(days=1000)

    assert retention_service.purge() == 0
    assert repository.get_by_email(clinician_email) is not None


def test_purge_does_nothing_when_the_stored_value_is_corrupted(
    retention_service, clinician_service, settings_repository, clock,
    repository, clinician, clinician_email, now
):
    """Verify that a corrupted retention value never causes accounts to be deleted."""
    clinician_service.revoke(clinician.user_id)
    settings_repository.set(RETENTION_SETTING_KEY, "garbage")
    clock.return_value = now + timedelta(days=1000)

    assert retention_service.purge() == 0
    assert repository.get_by_email(clinician_email) is not None


def test_purge_deletes_clinicians_revoked_longer_ago_than_the_retention(
    retention_service, clinician_service, clock, repository, refresh_repository,
    clinician, clinician_email, now
):
    """Verify that an expired revoked clinician is deleted together with its refresh tokens."""
    refresh_repository.add(
        RefreshToken(
            user_id=clinician.user_id,
            token_hash="a" * 64,
            expires_at=now + timedelta(days=7),
        )
    )
    retention_service.set_retention_days(30)
    clinician_service.revoke(clinician.user_id)
    clock.return_value = now + timedelta(days=31)

    deleted = retention_service.purge()

    assert deleted == 1
    assert repository.get_by_email(clinician_email) is None
    assert refresh_repository.get_by_hash("a" * 64) is None


def test_purge_keeps_clinicians_revoked_within_the_retention(
    retention_service, clinician_service, clock, repository, clinician, clinician_email, now
):
    """Verify that a revoked clinician is kept until the retention period has elapsed."""
    retention_service.set_retention_days(30)
    clinician_service.revoke(clinician.user_id)
    clock.return_value = now + timedelta(days=29)

    assert retention_service.purge() == 0
    assert repository.get_by_email(clinician_email) is not None


def test_purge_never_deletes_active_clinicians_or_administrators(
    retention_service, clock, repository, clinician, clinician_email, admin, admin_email, now
):
    """Verify that active accounts and administrators survive a purge, however much time passes."""
    retention_service.set_retention_days(1)
    clock.return_value = now + timedelta(days=1000)

    assert retention_service.purge() == 0
    assert repository.get_by_email(clinician_email) is not None
    assert repository.get_by_email(admin_email) is not None

#endregion