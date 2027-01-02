"""CONFIGURATION (SETTINGS)
    Description: Environment-driven configuration model and loader for the Gateway-Service microservice.
    Responsibility: Parses and validates gateway settings such as JWT secret, CORS origins, upstream routes, timeouts, and revocation TTL.
    Independence: Depends only on Python standard library modules, never on transport layers, business logic, or other microservices code.
"""

from __future__ import annotations

#region Import

# Standard library
import math
import os
from dataclasses import dataclass, field

#endregion

#region Configuration Constants

MIN_SECRET_LENGTH = 32
JWT_ALGORITHM = "HS256"

#endregion

#region Settings Model

@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for the Gateway-Service microservice."""

    cors_origins: list[str]
    # Secret shared with the auth-service: the gateway only verifies signatures
    jwt_secret: str
    # Routing table: path prefix -> base URL of the downstream service
    routes: dict[str, str] = field(default_factory=dict)
    timeout: float = 10.0
    jwt_algorithm: str = JWT_ALGORITHM
    # Shared with the auth-service: authenticates the internal revocation endpoint.
    # load_settings refuses an empty value; the endpoint still rejects every
    # request when the settings are built directly with an empty key.
    internal_api_key: str = ""
    # Shared with the ingestion-service: authenticates internal stream consumption.
    ingestion_internal_api_key: str = ""
    # How long a revocation is remembered, in seconds. It must not be shorter than
    # the access token lifetime of the auth-service (access_token_minutes * 60).
    access_token_ttl: float = 15 * 60

#endregion

#region Parsing and Loading

def parse_routes(raw: str) -> dict[str, str]:
    """Parse "/api/auth=http://auth-service:8000,/api/other=http://svc:8000".

    Args:
        raw: Comma-separated string of `prefix=upstream_url` entries from environment configuration.

    Returns:
        Mapping from normalized path prefixes to downstream service base URLs.

    Raises:
        ValueError: Raised when a non-empty entry lacks `=` or has an empty prefix or URL.
    """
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
        # Strip trailing slashes so downstream URL joins never produce duplicate slashes
        routes[prefix.strip().rstrip("/")] = url.strip().rstrip("/")
    return routes


def _read_positive_float(env, name: str, default: str) -> float:
    """Read an environment variable as a positive, finite number.

    Args:
        env: Environment mapping to read from.
        name: Name of the variable, used in the error message.
        default: Value used when the variable is not set.

    Returns:
        The parsed value.

    Raises:
        ValueError: Raised when the value is not a number, is not finite or is not positive.
    """
    raw = env.get(name, default)
    try:
        value = float(raw)
    except ValueError as error:
        raise ValueError(f"{name} must be a number, got {raw!r}") from error
    # NaN and infinity pass a plain "<= 0" check, so finiteness is tested explicitly
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number, got {raw!r}")
    return value


def load_settings(env=None) -> Settings:
    """Load and validate Gateway-Service settings from a mapping or `os.environ`.

    Args:
        env: Optional environment mapping; defaults to `os.environ` when omitted.

    Returns:
        Validated immutable `Settings` instance.

    Raises:
        RuntimeError: Raised when `JWT_SECRET` is missing or shorter than `MIN_SECRET_LENGTH`,
            or when `INTERNAL_API_KEY` is missing.
        ValueError: Raised when `UPSTREAM_ROUTES`, `UPSTREAM_TIMEOUT`, or `ACCESS_TOKEN_TTL` cannot be parsed.
    """
    env = os.environ if env is None else env
    secret = env.get("JWT_SECRET", "")
    if not secret:
        raise RuntimeError("JWT_SECRET is not set")
    if len(secret) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET must be at least {MIN_SECRET_LENGTH} characters long"
        )
    internal_key = env.get("INTERNAL_API_KEY", "")
    if not internal_key.strip():
        raise RuntimeError("INTERNAL_API_KEY is not set")
    ingestion_internal_key = env.get("INGESTION_INTERNAL_API_KEY", "").strip()
    origins = [
        o.strip()
        for o in env.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]
    return Settings(
        cors_origins=origins,
        jwt_secret=secret,
        routes=parse_routes(env.get("UPSTREAM_ROUTES", "")),
        timeout=_read_positive_float(env, "UPSTREAM_TIMEOUT", "10"),
        internal_api_key=internal_key,
        ingestion_internal_api_key=ingestion_internal_key,
        access_token_ttl=_read_positive_float(env, "ACCESS_TOKEN_TTL", str(15 * 60)),
    )

#endregion