"""BUSINESS LAYER (POLICY)
    Description: Route access and role-based authorization rules for the Gateway-Service microservice.
    Responsibility: Determines whether a request path and HTTP method are public and whether a caller role is permitted on a path prefix.
    Independence: Depends only on authentication role constants, never on transport layers or other microservices code.
"""

from __future__ import annotations

#region Import

# Business layer
from business.services.auth import ROLE_ADMIN, ROLE_CLINICIAN

#endregion

#region Route and Role Rules

# (method, path) pairs that need no token
PUBLIC_ROUTES = {
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/refresh"),
    ("POST", "/api/auth/logout"),
    ("POST", "/internal/revocations"),
}

# Path prefix -> roles allowed. A path with no matching prefix is denied to everyone.
ROLE_RULES: dict[str, frozenset[str]] = {
    "/api/auth": frozenset({ROLE_ADMIN, ROLE_CLINICIAN}),
    "/api/auth/clinicians": frozenset({ROLE_ADMIN}),
    "/api/ingestion": frozenset({ROLE_ADMIN}),
}

#endregion

#region Policy Evaluation

def is_public(method: str, path: str) -> bool:
    """Check whether a request method and path can be accessed without a token.

    Args:
        method: HTTP method name for the incoming request.
        path: Request URL path to check against public routes.

    Returns:
        True if the uppercase method and exact path match a public route, False otherwise.

    Raises:
        None.
    """
    return (method.upper(), path) in PUBLIC_ROUTES


def is_allowed(role: str, path: str, rules: dict[str, frozenset[str]] = ROLE_RULES) -> bool:
    """Apply the rule of the longest matching prefix; no rule means denied.

    Args:
        role: Role identifier of the authenticated caller.
        path: Request URL path being evaluated.
        rules: Mapping from path prefix to the frozenset of allowed role identifiers.

    Returns:
        True if the caller role is allowed by the longest matching path prefix, False otherwise.

    Raises:
        None.
    """
    best = None
    for prefix in rules:
        # Match full path segments only so "/api/auth" does not match "/api/authority"
        if path == prefix or path.startswith(prefix + "/"):
            # Prefer the most specific (longest) matching prefix over broader parent prefixes
            if best is None or len(prefix) > len(best):
                best = prefix
    return best is not None and role in rules[best]

#endregion