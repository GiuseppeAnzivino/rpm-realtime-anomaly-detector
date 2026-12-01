"""
PRESENTATION LAYER (AUTHENTICATION ROUTES)
Description: HTTP endpoints for login, refresh and logout and for the administration of clinician accounts and retention settings of the Auth-Service microservice.
Responsibility: Translates HTTP requests into calls to the services, checks that administration endpoints are called by an administrator, and translates business errors into HTTP status codes.
Independence: Contains no business logic and no data access: it only wires the request to the service.
"""

import uuid
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from api.schemas import (
    ClinicianResponse,
    CreateClinicianRequest,
    LoginRequest,
    LogoutRequest,
    PurgeResponse,
    RefreshRequest,
    RetentionSettingsRequest,
    RetentionSettingsResponse,
    TokenResponse,
    UpdateClinicianRequest,
)
from business.exceptions import (
    AccountRevokedError,
    AuthenticationError,
    DuplicateEmailError,
    UserNotFoundError,
)
from business.service import AuthService, ClinicianService
from business.tokens import decode_access_token
from data.models import User, UserRole
from data.repository import RefreshTokenRepository, SettingsRepository, UserRepository

router = APIRouter(prefix="/api/auth", tags=["auth"])

# auto_error is disabled so that a missing or malformed Authorization header
# is reported as 401, like any other authentication failure.
_bearer = HTTPBearer(auto_error=False)


#region Dependencies

def get_session(request: Request) -> Iterator[Session]:
    """
        Provide one database session per request, closed at the end.

        The session factory is stored in the application state at startup.
    """
    with request.app.state.session_factory() as session:
        yield session


def get_auth_service(
    request: Request, session: Session = Depends(get_session)
) -> AuthService:
    """
        Build the authentication service for the current request.

        The token settings are loaded once at startup and stored in the
        application state.
    """
    return AuthService(
        UserRepository(session),
        RefreshTokenRepository(session),
        request.app.state.token_settings,
    )


def get_clinician_service(
    request: Request, session: Session = Depends(get_session)
) -> ClinicianService:
    """
        Build the clinician account service for the current request.

        The gateway notifier is optional: without it a revocation is not announced.
    """
    notifier = getattr(request.app.state, "gateway_notifier", None)
    return ClinicianService(
        UserRepository(session),
        RefreshTokenRepository(session),
        SettingsRepository(session),
        on_revoked=notifier.notify_revoked if notifier else None,
    )

def require_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    """
        Allow the request only if it carries a valid access token of an administrator.

        The check is done here and does not rely on the gateway, because the
        service is also reachable directly.

        Returns:
            The claims of the access token.

        Raises:
            HTTPException: 401 if the token is missing, invalid, expired or not
                an access token; 403 if it belongs to a user who is not an administrator.
    """
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(credentials.credentials, request.app.state.token_settings)
    except AuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if claims.get("role") != UserRole.ADMIN.value:
        raise HTTPException(status_code=403, detail="Administrator role required")
    return claims


def _to_response(user: User) -> ClinicianResponse:
    """
        Convert a user entity into the response returned to administrators.

        The password hash is never copied.
    """
    return ClinicianResponse(
        user_id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        revoked_at=user.revoked_at,
        created_at=user.created_at,
    )

#endregion


#region Authentication Endpoints

@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest, service: AuthService = Depends(get_auth_service)
) -> TokenResponse:
    """
        Authenticate a user.

        Returns:
            The access token, the refresh token and the access token lifetime.

        Raises:
            HTTPException: 401 if the credentials are wrong or the account is disabled.
    """
    try:
        result = service.login(body.email, body.password)
    except AuthenticationError:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        expires_in=result.expires_in,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    body: RefreshRequest, service: AuthService = Depends(get_auth_service)
) -> TokenResponse:
    """
        Exchange a refresh token for a new access token and refresh token.

        The presented refresh token is revoked and cannot be used again.

        Returns:
            The new access token, the new refresh token and the access token lifetime.

        Raises:
            HTTPException: 401 if the refresh token is invalid, expired or revoked.
    """
    try:
        result = service.refresh(body.refresh_token)
    except AuthenticationError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        expires_in=result.expires_in,
    )


@router.post("/logout", status_code=204)
def logout(
    body: LogoutRequest, service: AuthService = Depends(get_auth_service)
) -> None:
    """
        Revoke a refresh token.

        Idempotent: an unknown or already revoked token still returns 204.
        The access token stays valid until it expires (15 minutes), because
        access tokens are stateless.
    """
    service.logout(body.refresh_token)

#endregion


#region Clinician Account Endpoints

@router.get(
    "/clinicians",
    response_model=list[ClinicianResponse],
    dependencies=[Depends(require_admin)],
)
def list_clinicians(
    service: ClinicianService = Depends(get_clinician_service),
) -> list[ClinicianResponse]:
    """
        List all clinician accounts, including revoked ones.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator.
    """
    return [_to_response(user) for user in service.list_clinicians()]


@router.post(
    "/clinicians",
    response_model=ClinicianResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_clinician(
    body: CreateClinicianRequest,
    service: ClinicianService = Depends(get_clinician_service),
) -> ClinicianResponse:
    """
        Create a clinician account.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator;
                409 if the email is already registered.
    """
    try:
        user = service.create(body.email, body.full_name, body.password)
    except DuplicateEmailError:
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    return _to_response(user)


@router.patch(
    "/clinicians/{user_id}",
    response_model=ClinicianResponse,
    dependencies=[Depends(require_admin)],
)
def update_clinician(
    user_id: uuid.UUID,
    body: UpdateClinicianRequest,
    service: ClinicianService = Depends(get_clinician_service),
) -> ClinicianResponse:
    """
        Change the name, email and/or password of a clinician account.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator;
                404 if the clinician does not exist; 409 if the account is
                revoked or the new email is already registered.
    """
    try:
        user = service.update(
            user_id,
            email=body.email,
            full_name=body.full_name,
            password=body.password,
        )
    except UserNotFoundError:
        raise HTTPException(status_code=404, detail="Clinician not found")
    except AccountRevokedError:
        raise HTTPException(status_code=409, detail="A revoked account cannot be modified")
    except DuplicateEmailError:
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    return _to_response(user)


@router.post(
    "/clinicians/{user_id}/revoke",
    status_code=204,
    dependencies=[Depends(require_admin)],
)
def revoke_clinician(
    user_id: uuid.UUID,
    service: ClinicianService = Depends(get_clinician_service),
) -> None:
    """
        Revoke a clinician account.

        Idempotent: revoking an already revoked account still returns 204.
        The access tokens already issued stay valid until they expire.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator;
                404 if the clinician does not exist.
    """
    try:
        service.revoke(user_id)
    except UserNotFoundError:
        raise HTTPException(status_code=404, detail="Clinician not found")


@router.post(
    "/clinicians/purge",
    response_model=PurgeResponse,
    dependencies=[Depends(require_admin)],
)
def purge_clinicians(
    service: ClinicianService = Depends(get_clinician_service),
) -> PurgeResponse:
    """
        Delete now the revoked clinicians whose retention period has expired.

        Does nothing when the retention period is disabled.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator.
    """
    return PurgeResponse(deleted=service.purge())

#endregion


#region Retention Settings Endpoints

@router.get(
    "/settings/retention",
    response_model=RetentionSettingsResponse,
    dependencies=[Depends(require_admin)],
)
def get_retention(
    service: ClinicianService = Depends(get_clinician_service),
) -> RetentionSettingsResponse:
    """
        Return how many days revoked accounts are kept; null means disabled.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator.
    """
    return RetentionSettingsResponse(revoked_retention_days=service.get_retention_days())


@router.put(
    "/settings/retention",
    response_model=RetentionSettingsResponse,
    dependencies=[Depends(require_admin)],
)
def put_retention(
    body: RetentionSettingsRequest,
    service: ClinicianService = Depends(get_clinician_service),
) -> RetentionSettingsResponse:
    """
        Set the retention period of revoked accounts, or disable the purge with null.

        Raises:
            HTTPException: 401 or 403 if the caller is not an administrator.
    """
    days = service.set_retention_days(body.revoked_retention_days)
    return RetentionSettingsResponse(revoked_retention_days=days)

#endregion