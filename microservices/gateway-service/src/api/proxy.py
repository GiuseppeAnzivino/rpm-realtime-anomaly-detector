"""REST forwarding to the downstream services."""
import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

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


@router.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def forward(request: Request):
    upstream = find_upstream(request.url.path, request.app.state.settings.routes)
    if upstream is None:
        return _error(404, "No route configured for this path")

    url = upstream + request.url.path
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