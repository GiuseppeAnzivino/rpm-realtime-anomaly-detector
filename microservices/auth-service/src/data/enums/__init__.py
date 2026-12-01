"""DATA ACCESS LAYER (ENUMS PACKAGE)
    Description: Public entry point of the enumerations package.
    Responsibility: Re-exports the enumerations shared across layers.
    Independence: Contains no logic; it only exposes the package's public API.
"""

from data.enums.user_role import UserRole

__all__ = ["UserRole"]