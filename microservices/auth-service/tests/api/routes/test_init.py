"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public router entrypoint of the routes package of the presentation layer.
    Responsibility: Verifies the shared prefix, OpenAPI tag, and inclusion of the auth, clinicians, and retention routers.
    Independence: Router-level unit tests, no database or external services needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from fastapi import APIRouter, FastAPI
import pytest

# Presentation layer
from api.routes import router
from api.routes.auth import router as auth_router
from api.routes.clinicians import router as clinicians_router
from api.routes.retention import router as retention_router

#endregion

#region Router Aggregation

def test_router_is_an_api_router():
    """Verify that the aggregated entrypoint is a FastAPI APIRouter instance."""
    assert isinstance(router, APIRouter)


def test_router_prefix_and_tags():
    """Verify that the aggregated router uses the /api/auth prefix and auth tag."""
    assert router.prefix == "/api/auth"
    assert router.tags == ["auth"]


@pytest.mark.parametrize(
    "sub_router",
    [auth_router, clinicians_router, retention_router],
    ids=["auth", "clinicians", "retention"],
)
def test_sub_router_routes_are_included(sub_router):
    """Verify that every endpoint of each sub-router is exposed under the shared prefix."""
    app = FastAPI()
    app.include_router(router)
    paths = app.openapi()["paths"]

    for route in sub_router.routes:
        exposed = paths[f"{router.prefix}{route.path}"]
        for method in route.methods:
            assert method.lower() in exposed
            assert "auth" in exposed[method.lower()]["tags"]

#endregion