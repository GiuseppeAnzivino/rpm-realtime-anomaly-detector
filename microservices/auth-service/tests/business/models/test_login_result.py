"""TEST SUITE (UNIT TESTS)
    Description: Tests of the LoginResult type of the business layer.
    Responsibility: Verifies the fields, the immutability and the equality of the result.
    Independence: Plain dataclass, no fixtures needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from dataclasses import FrozenInstanceError

# Third party
import pytest

# Business layer
from business.models import LoginResult
from business.models.login_result import LoginResult as LoginResultFromModule

#endregion

#region Structure Test

def test_login_result_exposes_its_fields():
    """Verify that the access token, the refresh token and the lifetime are exposed as given."""
    result = LoginResult(access_token="access", refresh_token="refresh", expires_in=900)

    assert result.access_token == "access"
    assert result.refresh_token == "refresh"
    assert result.expires_in == 900


def test_login_result_is_immutable():
    """Verify that a field cannot be changed once the result has been created."""
    result = LoginResult(access_token="access", refresh_token="refresh", expires_in=900)

    with pytest.raises(FrozenInstanceError):
        result.access_token = "other"  # type: ignore[misc]


def test_login_result_compares_by_value():
    """Verify that two results holding the same values are equal."""
    first = LoginResult("access", "refresh", 900)
    second = LoginResult("access", "refresh", 900)

    assert first == second


def test_package_reexports_the_same_class():
    """Verify that the package exposes the very same class defined in the module."""
    assert LoginResult is LoginResultFromModule

#endregion