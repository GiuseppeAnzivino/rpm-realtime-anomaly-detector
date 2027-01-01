"""TEST SUITE (UNIT TESTS)
    Description: Tests of the business.services package.
    Responsibility: Verifies the public names and that the re-exported objects are the ones defined in the modules.
    Independence: No dependencies.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Business layer
import business.services as package
from business.services import auth, ingestion_stream_hub, policy, revocations, routing

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported names."""
    assert sorted(package.__all__) == sorted(
        [
            "IngestionStreamHub",
            "ROLE_ADMIN",
            "ROLE_CLINICIAN",
            "RevokedUsers",
            "find_upstream",
            "is_allowed",
            "is_public",
            "validate_access_token",
        ]
    )


def test_exports_are_the_module_objects():
    """Verify that the re-exported objects are the ones defined in the modules."""
    assert package.IngestionStreamHub is ingestion_stream_hub.IngestionStreamHub
    assert package.ROLE_ADMIN == auth.ROLE_ADMIN
    assert package.ROLE_CLINICIAN == auth.ROLE_CLINICIAN
    assert package.validate_access_token is auth.validate_access_token
    assert package.is_allowed is policy.is_allowed
    assert package.is_public is policy.is_public
    assert package.find_upstream is routing.find_upstream
    assert package.RevokedUsers is revocations.RevokedUsers


# endregion
