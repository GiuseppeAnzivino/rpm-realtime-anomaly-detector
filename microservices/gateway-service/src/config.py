"""Gateway settings, read from environment variables."""
import os
from dataclasses import dataclass, field

MIN_SECRET_LENGTH = 32
JWT_ALGORITHM = "HS256"


@dataclass(frozen=True)
class Settings:
    cors_origins: list[str]
    # Secret shared with the auth-service: the gateway only verifies signatures
    jwt_secret: str
    # Routing table: path prefix -> base URL of the downstream service
    routes: dict[str, str] = field(default_factory=dict)
    timeout: float = 10.0
    jwt_algorithm: str = JWT_ALGORITHM
    # Shared with the auth-service: authenticates the internal revocation endpoint.
    # Empty means the endpoint rejects every request.
    internal_api_key: str = ""
    # How long a revocation is remembered, in seconds. It must not be shorter than
    # the access token lifetime of the auth-service (access_token_minutes * 60).
    access_token_ttl: float = 15 * 60


def parse_routes(raw: str) -> dict[str, str]:
    """Parse "/api/auth=http://auth-service:8000,/api/other=http://svc:8000"."""
    routes: dict[str, str] = {}
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        prefix, sep, url = item.partition("=")
        if not sep or not prefix.strip() or not url.strip():
            raise ValueError(
                f"Invalid route entry {item!r}: expected /prefix=http://host:port"
            )
        routes[prefix.strip().rstrip("/")] = url.strip().rstrip("/")
    return routes


def load_settings(env=None) -> Settings:
    env = os.environ if env is None else env
    secret = env.get("JWT_SECRET", "")
    if not secret:
        raise RuntimeError("JWT_SECRET is not set")
    if len(secret) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET must be at least {MIN_SECRET_LENGTH} characters long"
        )
    origins = [
        o.strip()
        for o in env.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]
    return Settings(
        cors_origins=origins,
        jwt_secret=secret,
        routes=parse_routes(env.get("UPSTREAM_ROUTES", "")),
        timeout=float(env.get("UPSTREAM_TIMEOUT", "10")),
        internal_api_key=env.get("INTERNAL_API_KEY", ""),
        access_token_ttl=float(env.get("ACCESS_TOKEN_TTL", str(15 * 60))),
    )