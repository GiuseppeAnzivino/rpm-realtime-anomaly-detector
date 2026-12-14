"""TESTS (PROXY ROUTING AND AUTH)
    Description: Integration test suite for REST proxy forwarding, error mapping, header filtering, auth, policy rules, and revocations.
    Responsibility: Verifies upstream request forwarding, downstream error handling, JWT validation, role authorization, and revocation enforcement.
    Independence: Exercises the Gateway-Service application with mock HTTP transports and test fixtures without modifying production code.
"""

from __future__ import annotations

#region Import

# Third party
import httpx
import pytest
from fastapi.testclient import TestClient

# Configuration layer
from config import Settings

# Main layer
from main import create_app

#endregion

#region Test Constants

SECRET = "x" * 32
ROUTES = {"/api/auth": "http://auth-service:8000"}

#endregion

#region Fixtures

@pytest.fixture(name="client_with")
def fixture_client_with():
    """Provide a factory creating a TestClient backed by an httpx mock transport."""
    clients = []

    def make(handler, routes=ROUTES):
        settings = Settings(
            cors_origins=["http://localhost:5173"], jwt_secret=SECRET, routes=routes
        )
        client = TestClient(create_app(settings, httpx.MockTransport(handler)))
        client.__enter__()  # starts the lifespan, which creates the httpx client
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)

#endregion

#region Forwarding and Upstream Error Tests

def test_forwards_request_to_upstream(client_with):
    """Ensure incoming requests and query strings are forwarded to the matching upstream URL."""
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
    """Ensure a 404 response is returned when no upstream route matches the path."""
    client = client_with(lambda request: httpx.Response(200), routes={})
    assert client.post("/api/auth/login").status_code == 404


def test_upstream_errors_pass_through_unchanged(client_with, auth_header):
    """Ensure non-network HTTP errors returned by upstream services pass through intact."""
    client = client_with(lambda request: httpx.Response(401, json={"detail": "bad"}))
    response = client.get("/api/auth/me", headers=auth_header())
    assert response.status_code == 401
    assert response.json() == {"detail": "bad"}


def test_returns_504_on_timeout(client_with, auth_header):
    """Ensure downstream timeouts map to a 504 Gateway Timeout response."""
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    client = client_with(handler)
    assert client.get("/api/auth/me", headers=auth_header()).status_code == 504


def test_returns_502_when_upstream_unreachable(client_with, auth_header):
    """Ensure downstream connection errors map to a 502 Bad Gateway response."""
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    client = client_with(handler)
    assert client.get("/api/auth/me", headers=auth_header()).status_code == 502


def test_hop_by_hop_headers_are_not_forwarded(client_with, auth_header):
    """Ensure hop-by-hop headers are stripped while custom headers are forwarded."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = request.headers
        return httpx.Response(200)

    client = client_with(handler)
    client.get(
        "/api/auth/me",
        headers={**auth_header(), "Upgrade": "websocket", "Proxy-Authorization": "secret", "X-Custom": "1"},
    )

    assert "upgrade" not in seen["headers"]
    assert "proxy-authorization" not in seen["headers"]
    assert seen["headers"]["x-custom"] == "1"


def test_multiple_set_cookie_headers_are_preserved(client_with, auth_header):
    """Ensure multiple Set-Cookie headers from upstream responses are all preserved."""
    def handler(request):
        return httpx.Response(
            200, headers=[("set-cookie", "a=1"), ("set-cookie", "b=2")]
        )

    client = client_with(handler)
    response = client.get("/api/auth/me", headers=auth_header())
    assert response.headers.get_list("set-cookie") == ["a=1", "b=2"]

#endregion

#region Authentication and Authorization Tests

# --- authentication and authorization ---


def test_public_routes_need_no_token(client_with):
    """Ensure public auth endpoints succeed without a bearer token."""
    client = client_with(lambda request: httpx.Response(200))
    for path in ("/api/auth/login", "/api/auth/refresh", "/api/auth/logout"):
        assert client.post(path).status_code == 200


def test_missing_token_gets_401_and_is_not_forwarded(client_with):
    """Ensure protected routes reject missing tokens with 401 before calling upstream."""
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200)

    client = client_with(handler)
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert calls == []


def test_malformed_authorization_header_gets_401(client_with):
    """Ensure a non-Bearer Authorization header is rejected with 401."""
    client = client_with(lambda request: httpx.Response(200))
    response = client.get("/api/auth/me", headers={"Authorization": "Token abc"})
    assert response.status_code == 401


def test_token_with_wrong_signature_gets_401(client_with, auth_header):
    """Ensure tokens signed with an invalid secret are rejected with 401."""
    client = client_with(lambda request: httpx.Response(200))
    response = client.get("/api/auth/me", headers=auth_header(secret="y" * 32))
    assert response.status_code == 401


def test_expired_token_gets_401(client_with, auth_header):
    """Ensure expired access tokens are rejected with 401."""
    client = client_with(lambda request: httpx.Response(200))
    response = client.get("/api/auth/me", headers=auth_header(minutes=-1))
    assert response.status_code == 401


def test_refresh_type_token_gets_401(client_with, auth_header):
    """Ensure tokens with type other than access are rejected with 401."""
    client = client_with(lambda request: httpx.Response(200))
    response = client.get("/api/auth/me", headers=auth_header(token_type="refresh"))
    assert response.status_code == 401


def test_clinician_is_allowed_on_auth_prefix(client_with, auth_header):
    """Ensure a clinician role is permitted on the /api/auth prefix."""
    client = client_with(lambda request: httpx.Response(200))
    response = client.get("/api/auth/me", headers=auth_header(role="clinician"))
    assert response.status_code == 200


def test_prefix_without_a_rule_gets_403(client_with, auth_header):
    """Ensure authenticated requests to unconfigured policy prefixes return 403."""
    routes = {"/api/other": "http://other:8000"}
    client = client_with(lambda request: httpx.Response(200), routes=routes)
    response = client.get("/api/other/x", headers=auth_header(role="admin"))
    assert response.status_code == 403


def test_preflight_needs_no_token(client_with):
    """Ensure CORS preflight OPTIONS requests succeed without a bearer token."""
    client = client_with(lambda request: httpx.Response(200))
    response = client.options(
        "/api/auth/me",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200


def test_forwards_delete_clinician_to_upstream_and_returns_204(client_with, auth_header):
    """Ensure DELETE requests to clinician endpoints forward properly and return 204."""
    seen = {}
    clinician_id = "11111111-1111-1111-1111-111111111111"

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["method"] = request.method
        return httpx.Response(204)

    client = client_with(handler)
    response = client.delete(
        f"/api/auth/clinicians/{clinician_id}",
        headers=auth_header(role="admin"),
    )

    assert response.status_code == 204
    assert response.content == b""
    assert seen["url"] == f"http://auth-service:8000/api/auth/clinicians/{clinician_id}"
    assert seen["method"] == "DELETE"

#endregion

#region Revocation Enforcement Tests

def test_revoked_user_gets_401_and_is_not_forwarded(client_with, auth_header):
    """Ensure a revoked user is rejected with 401 without forwarding to upstream."""
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200)

    client = client_with(handler)
    client.app.state.revoked_users.add("42")  # sub of auth_header()

    response = client.get("/api/auth/me", headers=auth_header())

    assert response.status_code == 401
    assert response.json() == {"detail": "Account revoked"}
    assert calls == []


def test_other_users_are_not_affected_by_a_revocation(client_with, auth_header):
    """Ensure revoking one user does not block requests from other authenticated users."""
    client = client_with(lambda request: httpx.Response(200))
    client.app.state.revoked_users.add("someone-else")

    response = client.get("/api/auth/me", headers=auth_header())

    assert response.status_code == 200


def test_revoked_user_can_still_reach_the_public_routes(client_with):
    """Ensure revoked user IDs can still access public routes that require no token."""
    client = client_with(lambda request: httpx.Response(200))
    client.app.state.revoked_users.add("42")

    assert client.post("/api/auth/login").status_code == 200

#endregion