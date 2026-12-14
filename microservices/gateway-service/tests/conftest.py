"""TESTS (PYTEST FIXTURES AND ENVIRONMENT DEFAULTS)
    Description: Shared pytest fixtures and default environment variables for Gateway-Service test execution.
    Responsibility: Initializes default JWT and internal API key environment variables and provides a bearer token header factory fixture.
    Independence: Sets fallback environment values and builds test JWT headers using standard library, PyJWT, and pytest without touching production code.
"""

from __future__ import annotations

#region Import

# Standard library
import os
from datetime import datetime, timedelta, timezone

# Third party
import jwt
import pytest

#endregion

#region Environment Defaults

os.environ.setdefault("JWT_SECRET", "x" * 32)
os.environ.setdefault("INTERNAL_API_KEY", "k" * 32)

#endregion

#region Fixtures

@pytest.fixture(name="auth_header")
def fixture_auth_header():
    """Provide a fixture factory that builds signed Bearer Authorization headers for tests."""
    def make(role="admin", secret="x" * 32, minutes=15, token_type="access"):
        now = datetime.now(timezone.utc)
        claims = {
            "sub": "42",
            "role": role,
            "type": token_type,
            "iat": now,
            "exp": now + timedelta(minutes=minutes),
        }
        token = jwt.encode(claims, secret, algorithm="HS256")
        return {"Authorization": f"Bearer {token}"}

    return make

#endregion