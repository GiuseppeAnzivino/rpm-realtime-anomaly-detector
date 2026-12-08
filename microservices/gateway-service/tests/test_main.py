from fastapi.testclient import TestClient

from config import Settings
from main import app, create_app


def test_health_returns_ok():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_app_returns_independent_instances():
    assert create_app() is not create_app()


def test_unknown_path_returns_404():
    client = TestClient(create_app())
    assert client.get("/does-not-exist").status_code == 404


def test_cors_allows_configured_origin():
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