"""TEST SUITE (TOKEN SCHEMA VALIDATION TESTS)
    Description: Verifies the validation rules and default values of the token response schema.
    Responsibility: Ensures token responses apply the expected default values and require the mandatory access and refresh token fields.
    Independence: Isolated unit tests that validate schema behavior without requiring application startup, database access, or external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

import pytest
from pydantic import ValidationError

from api.schemas import TokenResponse

#endregion

#region Token Response Validation Tests

def test_token_response_defaults_to_bearer():
    """Verify that the token response defaults to the bearer token type."""
    response = TokenResponse(
        access_token="token",
        refresh_token="refresh",
        expires_in=900,
    )
    assert response.token_type == "bearer"


def test_token_response_keeps_the_refresh_token():
    """Verify that the token response carries the refresh token."""
    response = TokenResponse(
        access_token="token",
        refresh_token="refresh",
        expires_in=900,
    )
    assert response.refresh_token == "refresh"


def test_token_response_requires_the_refresh_token():
    """Verify that a token response cannot be created without a refresh token."""
    with pytest.raises(ValidationError):
        TokenResponse(access_token="token", expires_in=900)

#endregion