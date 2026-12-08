"""TEST SUITE (UNIT TESTS)
    Description: Contains unit tests for the UserRole enumeration of the Auth-Service microservice.
    Responsibility: Verifies the supported role values, their string behavior and the rejection of unknown roles.
    Independence: Uses pytest only, without requiring a database or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third-party testing imports
import pytest

# Internal application import
from data.enums import UserRole

#endregion

#region Correct Value Test

def test_user_role_values_are_stable():
    """
    Verify that the role values match the ones stored in the database and used in tokens.

    Asserts:
        The enumeration contains exactly the clinician and admin roles.
    """
    assert {role.value for role in UserRole} == {"clinician", "admin"}

#endregion

#region Unknown Value Test

def test_user_role_rejects_unknown_value():
    """
    Verify that an unsupported role value is rejected.

    Asserts:
        Building a role from an unknown value raises ValueError.
    """
    with pytest.raises(ValueError):
        UserRole("superuser")

#endregion

#region Building Test

def test_user_role_behaves_as_string():
    """
    Verify that role members can be used wherever a string is expected.

    Asserts:
        A member compares equal to its string value.
    """
    assert UserRole.ADMIN == "admin"
    assert UserRole.CLINICIAN == "clinician"


def test_user_role_is_built_from_value():
    """
    Verify that a role can be built from its stored value.

    Asserts:
        Looking up the value "admin" returns the ADMIN member.
    """
    assert UserRole("admin") is UserRole.ADMIN

#endregion