"""PRESENTATION LAYER (AUTHENTICATION ROUTES)
    Description: HTTP endpoints for login, refresh and logout.
    Responsibility: Handles authentication requests and translates business errors into HTTP status codes.
    Independence: Delegates authentication operations to the AuthService.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from fastapi import APIRouter, Depends, HTTPException

from api.schemas import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
)
from business.services import AuthService
from exceptions import AuthenticationError

from .dependencies import get_auth_service

#endregion

router = APIRouter()

#region Login Endpoints

@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """
    Authenticate a user.

    Returns:
        The access token, refresh token and access token lifetime.

    Raises:
        HTTPException: 401 if the credentials are wrong or the account is disabled.
    """

    try:
        result = service.login(body.email, body.password)
    except AuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        expires_in=result.expires_in,
    )

#endregion

#region Refreshing Endpoint

@router.post("/refresh", response_model=TokenResponse)
def refresh(
    body: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """
    Exchange a refresh token for a new access token and refresh token.

    The presented refresh token is revoked and cannot be used again.

    Returns:
        The new access token, refresh token and access token lifetime.

    Raises:
        HTTPException: 401 if the refresh token is invalid, expired or revoked.
    """

    try:
        result = service.refresh(body.refresh_token)
    except AuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token",
        )

    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        expires_in=result.expires_in,
    )

#endregion

#region Logout Endpoint

@router.post("/logout", status_code=204)
def logout(
    body: LogoutRequest,
    service: AuthService = Depends(get_auth_service),
) -> None:
    """
    Revoke a refresh token.

    Idempotent: an unknown or already revoked token still returns 204.
    The access token stays valid until it expires because access tokens are stateless.
    """

    service.logout(body.refresh_token)

#endregion