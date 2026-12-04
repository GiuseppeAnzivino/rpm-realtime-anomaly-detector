"""BUSINESS LAYER (SECURITY PACKAGE)
    Description: Groups password hashing and token handling utilities for the Auth-Service microservice.
    Responsibility: Re-exports security and token helpers so callers can import them from a single location.
    Independence: Contains no logic of its own; it only exposes the public interface of the security modules.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from business.security.security import (
    hash_password,
    needs_rehash,
    verify_password,
)
from business.security.tokens import (
    TokenSettings,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    get_token_settings,
    hash_refresh_token,
)

#endregion

__all__ = [
    "TokenSettings",
    "create_access_token",
    "decode_access_token",
    "generate_refresh_token",
    "get_token_settings",
    "hash_password",
    "hash_refresh_token",
    "needs_rehash",
    "verify_password",
]