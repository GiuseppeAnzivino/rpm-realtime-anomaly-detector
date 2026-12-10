"""REST forwarding to the downstream services, behind token validation."""
import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from business.auth import InvalidTokenError, validate_access_token
from business.policy import is_allowed, is_public
from business.routing import find_upstream

router = APIRouter()

HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}
# httpx already decodes the body, so the encoding header no longer applies
RESPONSE_DROPPED = HOP_BY_HOP | {"content-encoding"}


def _filter(headers, dropped):
    return {k: v for k, v in headers.items() if k.lower() not in dropped}


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail})


def _bearer_token(request: Request) -> str | None:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    token = token.strip()
    return token if scheme.lower() == "bearer" and token else None


@router.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def forward(request: Request):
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
    for key, value in resp.headers.multi_items():
        if key.lower() not in RESPONSE_DROPPED:
            response.headers.append(key, value)
    return response