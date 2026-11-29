from fastapi.testclient import TestClient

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