import httpx
import pytest
from fastapi.testclient import TestClient

from config import Settings
from main import create_app

ROUTES = {"/api/auth": "http://auth-service:8000"}


@pytest.fixture(name="client_with")
def fixture_client_with():
    clients = []

    def make(handler, routes=ROUTES):
        settings = Settings(cors_origins=["http://localhost:5173"], routes=routes, jwt_secret="x" * 32)
        client = TestClient(create_app(settings, httpx.MockTransport(handler)))
        client.__enter__()  # starts the lifespan, which creates the httpx client
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


def test_forwards_request_to_upstream(client_with):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["method"] = request.method
        seen["body"] = request.content
        return httpx.Response(200, json={"ok": True})

    client = client_with(handler)
    response = client.post("/api/auth/login?x=1", content=b"payload")

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert seen["url"] == "http://auth-service:8000/api/auth/login?x=1"
    assert seen["method"] == "POST"
    assert seen["body"] == b"payload"


def test_returns_404_when_no_route(client_with):
    client = client_with(lambda request: httpx.Response(200), routes={})
    response = client.get("/api/auth/login")
    assert response.status_code == 404


def test_upstream_errors_pass_through_unchanged(client_with):
    client = client_with(lambda request: httpx.Response(401, json={"detail": "bad"}))
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "bad"}


def test_returns_504_on_timeout(client_with):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    client = client_with(handler)
    assert client.get("/api/auth/me").status_code == 504


def test_returns_502_when_upstream_unreachable(client_with):
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    client = client_with(handler)
    assert client.get("/api/auth/me").status_code == 502


def test_hop_by_hop_headers_are_not_forwarded(client_with):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = request.headers
        return httpx.Response(200)

    client = client_with(handler)
    client.get(
        "/api/auth/me",
        headers={"Upgrade": "websocket", "Proxy-Authorization": "secret", "X-Custom": "1"},
    )

    assert "upgrade" not in seen["headers"]
    assert "proxy-authorization" not in seen["headers"]
    assert seen["headers"]["x-custom"] == "1"


def test_multiple_set_cookie_headers_are_preserved(client_with):
    def handler(request):
        return httpx.Response(
            200, headers=[("set-cookie", "a=1"), ("set-cookie", "b=2")]
        )

    client = client_with(handler)
    response = client.get("/api/auth/me")
    assert response.headers.get_list("set-cookie") == ["a=1", "b=2"]