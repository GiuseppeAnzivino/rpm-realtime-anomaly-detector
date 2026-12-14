"""API LAYER (PROXY)
    Description: Reverse proxy of the Gateway-Service microservice.
    Responsibility: Forwards the authenticated HTTP requests to the upstream service that owns the path prefix.
    Independence: Depends on the business layer for authentication and policy, never on the other microservices code.
"""

from __future__ import annotations

#region Import

# Third party
import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

# Business layer
from business.auth import InvalidTokenError, validate_access_token
from business.policy import is_allowed, is_public
from business.routing import find_upstream

#endregion

#region Router and Header Constants

router = APIRouter()

HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}
# httpx already decodes the body, so the encoding header no longer applies
RESPONSE_DROPPED = HOP_BY_HOP | {"content-encoding"}

#endregion

#region Request Helpers

def _filter(headers, dropped):
    """Return a header mapping excluding any hop-by-hop or dropped headers.

    Args:
        headers: Mapping or header collection supporting case-insensitive lookup.
        dropped: Collection of lowercase header names to exclude.

    Returns:
        Dictionary of filtered header key-value pairs.

    Raises:
        None.
    """
    return {k: v for k, v in headers.items() if k.lower() not in dropped}


def _error(status: int, detail: str) -> JSONResponse:
    """Build a JSON error response with a standard detail payload.

    Args:
        status: HTTP status code for the error response.
        detail: Human-readable error message included in the response body.

    Returns:
        JSONResponse containing the error detail and status code.

    Raises:
        None.
    """
    return JSONResponse(status_code=status, content={"detail": detail})


def _bearer_token(request: Request) -> str | None:
    """Extract the bearer token from an incoming request's Authorization header.

    Args:
        request: Incoming FastAPI HTTP request.

    Returns:
        Bearer token string if present and non-empty, otherwise None.

    Raises:
        None.
    """
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    token = token.strip()
    return token if scheme.lower() == "bearer" and token else None

#endregion

#region Proxy Route

@router.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def forward(request: Request):
    """Authenticate, authorize, and forward an HTTP request to a downstream service.

    Args:
        request: Incoming FastAPI HTTP request targeting an API route.

    Returns:
        HTTP response mirroring the downstream service status, body, and non-dropped headers,
        or a JSON error response when authentication, authorization, routing, or proxying fails.

    Raises:
        None.
    """
    path = request.url.path
    settings = request.app.state.settings

    if not is_public(request.method, path):
        token = _bearer_token(request)
        if token is None:
            return _error(401, "Missing access token")
        try:
            caller = validate_access_token(token, settings.jwt_secret, settings.jwt_algorithm)
        except InvalidTokenError:
            return _error(401, "Invalid or expired access token")
        # Check revocation after token validation so revoked tokens are rejected even if still valid
        if request.app.state.revoked_users.is_revoked(caller.user_id):
            return _error(401, "Account revoked")
        if not is_allowed(caller.role, path):
            return _error(403, "Insufficient permissions")
    upstream = find_upstream(path, settings.routes)
    if upstream is None:
        return _error(404, "No route configured for this path")

    url = upstream + path
    if request.url.query:
        url += "?" + request.url.query

    try:
        resp = await request.app.state.http_client.request(
            request.method,
            url,
            content=await request.body(),
            headers=_filter(request.headers, HOP_BY_HOP),
        )
    except httpx.TimeoutException:
        return _error(504, "The downstream service timed out")
    except httpx.HTTPError:
        return _error(502, "The downstream service is unreachable")

    response = Response(content=resp.content, status_code=resp.status_code)
    # Preserve multi-value response headers (such as multiple Set-Cookie headers)
    for key, value in resp.headers.multi_items():
        if key.lower() not in RESPONSE_DROPPED:
            response.headers.append(key, value)
    return response

#endregion