"""TEST SUITE (RETENTION SCHEMA VALIDATION TESTS)
    Description: Verifies the validation rules of the retention settings request and response schemas.
    Responsibility: Ensures retention settings accept valid values, allow null to disable the purge, and reject missing or out-of-range values; ensures the purge response carries the number of deleted accounts.
    Independence: Isolated unit tests that validate schema behavior without requiring application startup, database access, or external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

import pytest
from pydantic import ValidationError

from api.schemas import (
    PurgeResponse,
    RetentionSettingsRequest,
    RetentionSettingsResponse,
)

#endregion

#region Retention Settings Request Validation Tests

def test_retention_accepts_a_number_of_days():
    """Verify that a valid number of days is kept."""
    assert RetentionSettingsRequest(revoked_retention_days=30).revoked_retention_days == 30


def test_retention_accepts_null_to_disable_the_purge():
    """Verify that null is accepted and means the purge is disabled."""
    assert RetentionSettingsRequest(revoked_retention_days=None).revoked_retention_days is None


@pytest.mark.parametrize("days", [0, -5, 4000])
def test_retention_rejects_out_of_range_values(days):
    """Verify that values outside 1-3650 days are rejected."""
    with pytest.raises(ValidationError):
        RetentionSettingsRequest(revoked_retention_days=days)


def test_retention_rejects_an_empty_body():
    """Verify that the field is required, so an empty body does not silently disable the purge."""
    with pytest.raises(ValidationError):
        RetentionSettingsRequest()

#endregion

#region Retention Settings Response Validation Tests

def test_retention_response_accepts_a_number_of_days():
    """Verify that the response keeps the retention period in days."""
    assert RetentionSettingsResponse(revoked_retention_days=30).revoked_retention_days == 30


def test_retention_response_accepts_null_for_a_disabled_purge():
    """Verify that the response accepts null, meaning the purge is disabled."""
    assert RetentionSettingsResponse(revoked_retention_days=None).revoked_retention_days is None

#endregion

#region Purge Response Validation Tests

@pytest.mark.parametrize("deleted", [0, 3])
def test_purge_response_keeps_the_number_of_deleted_accounts(deleted):
    """Verify that the response keeps the number of deleted accounts, including zero."""
    assert PurgeResponse(deleted=deleted).deleted == deleted


def test_purge_response_requires_the_number_of_deleted_accounts():
    """Verify that the response cannot be built without the number of deleted accounts."""
    with pytest.raises(ValidationError):
        PurgeResponse()

#endregion