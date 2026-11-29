"""Gateway settings, read from environment variables."""
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    cors_origins: list[str]
    # Routing table: path prefix -> base URL of the downstream service
    routes: dict[str, str] = field(default_factory=dict)
    timeout: float = 10.0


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
    origins = [
        o.strip()
        for o in env.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]
    return Settings(
        cors_origins=origins,
        routes=parse_routes(env.get("UPSTREAM_ROUTES", "")),
        timeout=float(env.get("UPSTREAM_TIMEOUT", "10")),
    )