"""Access policy: which routes are public and which roles may use each prefix."""
from business.auth import ROLE_ADMIN, ROLE_CLINICIAN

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
    "/api/auth/settings": frozenset({ROLE_ADMIN}),
}


def is_public(method: str, path: str) -> bool:
    return (method.upper(), path) in PUBLIC_ROUTES


def is_allowed(role: str, path: str, rules: dict[str, frozenset[str]] = ROLE_RULES) -> bool:
    """Apply the rule of the longest matching prefix; no rule means denied."""
    best = None
    for prefix in rules:
        if path == prefix or path.startswith(prefix + "/"):
            if best is None or len(prefix) > len(best):
                best = prefix
    return best is not None and role in rules[best]