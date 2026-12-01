import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest

os.environ.setdefault("JWT_SECRET", "x" * 32)
os.environ.setdefault("INTERNAL_API_KEY", "k" * 32)


@pytest.fixture(name="auth_header")
def fixture_auth_header():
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