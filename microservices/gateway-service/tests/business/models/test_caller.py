"""TEST SUITE (UNIT TESTS)
    Description: Tests of the caller model.
    Responsibility: Verifies the fields, the equality by value and the immutability of the caller.
    Independence: No dependencies.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
import dataclasses

# Third party
import pytest

# Business layer
from business.models.caller import Caller

#endregion

#region Caller Tests

def test_caller_exposes_its_fields():
    """Verify that the caller keeps user id, role and token expiry."""
    caller = Caller(user_id="42", role="admin", exp=1700000000.0)

    assert (caller.user_id, caller.role, caller.exp) == ("42", "admin", 1700000000.0)


def test_callers_with_the_same_values_are_equal():
    """Verify that two callers with the same values are equal."""
    assert Caller("42", "admin", 1.0) == Caller("42", "admin", 1.0)


def test_callers_with_different_values_are_different():
    """Verify that callers differing in a field are not equal."""
    assert Caller("42", "admin", 1.0) != Caller("42", "clinician", 1.0)


def test_caller_is_immutable():
    """Verify that the fields of a caller cannot be modified."""
    caller = Caller("42", "admin", 1.0)

    with pytest.raises(dataclasses.FrozenInstanceError):
        caller.role = "clinician"

#endregion