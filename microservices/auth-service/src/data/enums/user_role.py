"""DATA ACCESS LAYER (USER ROLE ENUM)
    Description: Defines the set of application roles available to authenticated users.
    Responsibility: Provides the single source of truth for the roles an account can have.
    Independence: Contains no persistence or authorization logic; it only enumerates the supported roles.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library imports
from enum import Enum

#endregion

#region User Roles

class UserRole(str, Enum):
    """
    Defines the application roles available to authenticated users.
    Inheriting from str allows enum values to be used as strings when required.
    """

    CLINICIAN = "clinician"
    ADMIN = "admin"

#endregion