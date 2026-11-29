"""Route matching: which downstream service handles a given path."""


def find_upstream(path: str, routes: dict[str, str]) -> str | None:
    """Return the base URL for the longest prefix matching `path`, or None.

    A prefix matches the path itself or any sub-path ("/api/a" matches
    "/api/a" and "/api/a/1", but not "/api/ab").
    """
    best_prefix = None
    for prefix in routes:
        if path == prefix or path.startswith(prefix + "/"):
            if best_prefix is None or len(prefix) > len(best_prefix):
                best_prefix = prefix
    return routes[best_prefix] if best_prefix is not None else None