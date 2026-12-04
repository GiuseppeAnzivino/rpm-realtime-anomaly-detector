"""PRESENTATION LAYER (API DEPENDENCIES)
    Description: Shared dependencies used by the Auth-Service API routes.
    Responsibility: Provides database sessions, constructs business services and verifies administrator authorization.
    Independence: Connects the presentation layer to the business and data layers through dependency injection.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import
from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from business.services import AuthService, ClinicianService, RetentionService
from business.security import decode_access_token
from data.enums import UserRole
from data.repositories import (
    RefreshTokenRepository,
    SettingsRepository,
    UserRepository,
)
from exceptions import AuthenticationError
#endregion

# Missing or malformed Authorization headers are handled as authentication failures.
_bearer = HTTPBearer(auto_error=False)

#region Database and Service Dependencies

def get_session(request: Request) -> Iterator[Session]:
    """Provide one database session per request, closed at the end."""

    with request.app.state.session_factory() as session:
        yield session


def get_auth_service(
    request: Request,
    session: Session = Depends(get_session),
) -> AuthService:
    """Build the authentication service for the current request."""

    return AuthService(
        UserRepository(session),
        RefreshTokenRepository(session),
        request.app.state.token_settings,
    )

def get_clinician_service(
    request: Request,
    session: Session = Depends(get_session),
) -> ClinicianService:
    """Build the clinician service for the current request."""
    notifier = getattr(request.app.state, "gateway_notifier", None)
    return ClinicianService(
        UserRepository(session),
        RefreshTokenRepository(session),
        on_revoked=notifier.notify_revoked if notifier else None,
    )


def get_retention_service(
    session: Session = Depends(get_session),
) -> RetentionService:
    """Build the RetentionService for the current request."""
    return RetentionService(
        UserRepository(session),
        SettingsRepository(session),
    )

#endregion

#region Authorization Dependencies

def require_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    """
    Allow the request only if it carries a valid access token of an administrator.

    The check is performed by the service itself and does not rely on the gateway.

    Returns:
        The claims of the access token.

    Raises:
        HTTPException: 401 if the token is missing, invalid, expired or not
            an access token; 403 if it belongs to a non-administrator.
    """

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = decode_access_token(
            credentials.credentials,
            request.app.state.token_settings,
        )
    except AuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if claims.get("role") != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=403,
            detail="Administrator role required",
        )

    return claims

#endregion