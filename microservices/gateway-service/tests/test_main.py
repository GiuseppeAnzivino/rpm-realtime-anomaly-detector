"""TESTS (APPLICATION FACTORY AND CORS)
    Description: Test suite for Gateway-Service application factory behavior, health endpoint, unknown routes, and CORS preflight handling.
    Responsibility: Verifies `/health`, independent `create_app` instances, 404 responses on missing paths, and allowed/rejected CORS origins and methods.
    Independence: Tests the FastAPI application and CORS middleware using `TestClient` without modifying production code.
"""

from __future__ import annotations

#region Import

# Third party
from fastapi.testclient import TestClient

# Configuration layer
from config import Settings

# Main layer
from main import app, create_app

#endregion

#region Health and Factory Tests

def test_health_returns_ok():
    """Ensure `/health` responds with HTTP 200 and `{"status": "ok"}`."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_app_returns_independent_instances():
    """Ensure `create_app` creates distinct FastAPI application instances on each call."""
    assert create_app() is not create_app()


def test_unknown_path_returns_404():
    """Ensure requests to unregistered paths return HTTP 404."""
    client = TestClient(create_app())
    assert client.get("/does-not-exist").status_code == 404

#endregion

#region CORS Middleware Tests

def test_cors_allows_configured_origin():
    """Ensure preflight requests from a configured CORS origin include the allow-origin header."""
    settings = Settings(cors_origins=["http://localhost:5173"], jwt_secret="x" * 32)
    client = TestClient(create_app(settings))
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_rejects_unknown_origin():
    """Ensure preflight requests from an unconfigured origin omit the allow-origin header."""
    settings = Settings(cors_origins=["http://localhost:5173"], jwt_secret="x" * 32)
    client = TestClient(create_app(settings))
    response = client.options(
        "/health",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_cors_allows_delete_method_for_configured_origin():
    """Ensure preflight DELETE requests for a configured origin allow the DELETE method."""
    settings = Settings(cors_origins=["http://localhost:5173"], jwt_secret="x" * 32)
    client = TestClient(create_app(settings))
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "DELETE",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    allowed_methods = {
        m.strip().upper()
        for m in response.headers["access-control-allow-methods"].split(",")
    }
    assert "DELETE" in allowed_methods

#endregion