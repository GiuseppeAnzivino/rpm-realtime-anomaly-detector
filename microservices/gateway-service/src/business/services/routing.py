"""BUSINESS LAYER (ROUTING)
    Description: Downstream service route lookup by longest matching path prefix for the Gateway-Service microservice.
    Responsibility: Resolves an incoming request path to the configured upstream base URL using prefix matching rules.
    Independence: Depends only on Python built-ins, never on transport layers or other microservices code.
"""

from __future__ import annotations

#region Upstream Routing

def find_upstream(path: str, routes: dict[str, str]) -> str | None:
    """Return the base URL for the longest prefix matching `path`, or None.

    A prefix matches the path itself or any sub-path ("/api/a" matches
    "/api/a" and "/api/a/1", but not "/api/ab").

    Args:
        path: Incoming request URL path to match against configured prefixes.
        routes: Mapping from path prefix strings to downstream service base URLs.

    Returns:
        Upstream base URL associated with the longest matching prefix, or None if no prefix matches.

    Raises:
        None.
    """
    best_prefix = None
    for prefix in routes:
        # Require full segment boundaries so "/api/a" never matches "/api/ab"
        if path == prefix or path.startswith(prefix + "/"):
            # Pick the longest matching prefix to resolve nested route rules deterministically
            if best_prefix is None or len(prefix) > len(best_prefix):
                best_prefix = prefix
    return routes[best_prefix] if best_prefix is not None else None

#endregion