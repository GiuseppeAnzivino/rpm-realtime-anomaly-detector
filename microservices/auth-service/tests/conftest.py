"""TEST SUITE (SHARED FIXTURES)
    Description: Provides the pytest fixtures shared by the Auth-Service test suite.
    Responsibility: Supplies an isolated in-memory database session, user fixtures and repository instances to every test that needs persistence.
    Independence: Uses an in-memory SQLite database, without requiring an external database instance or other application services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import datetime, timezone
from functools import partial
from unittest.mock import Mock

# Third-party testing and ORM imports
import pytest
from argon2 import PasswordHasher
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

# Internal application import
from business.security import hash_password
from business.services import AuthService, ClinicianService, RetentionService
from business.security import TokenSettings
from data.enums import UserRole
from data.models import Base, User
from data.repositories import (
    RefreshTokenRepository,
    SettingsRepository,
    UserRepository,
)

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.routes import router
from business.security import decode_access_token

MIN_SECRET_LENGTH = 32

#endregion

#region Routes Constants fixtures

@pytest.fixture(name="clinicians_url")
def fixture_clinicians_url() -> str:
    """Provide the base URL of the clinician administration endpoints."""
    return "/api/auth/clinicians"

@pytest.fixture(name="retention_url")
def fixture_retention_url() -> str:
    """Provide the URL of the retention settings endpoint."""
    return "/api/auth/settings/retention"

@pytest.fixture(name="purge_url")
def fixture_purge_url(clinicians_url) -> str:
    """Provide the URL of the purge endpoint."""
    return f"{clinicians_url}/purge"

@pytest.fixture(name="new_clinician_body")
def fixture_new_clinician_body(clinician_password) -> dict:
    """Provide a valid request body to create a new clinician through the API."""
    return {
        "email": "new@example.com",
        "full_name": "New Clinician",
        "password": clinician_password,
    }

#endregion

#region Sessions Fixtures

@pytest.fixture(name="session")
def fixture_session():
    """
    Provide a database session backed by an isolated in-memory SQLite database.

    Creates all ORM tables before yielding the session and disposes of the
    database engine after the test completes.

    Yields:
        Session: An active SQLAlchemy session connected to the test database.
    """
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()

@pytest.fixture(name="foreign_key_session")
def fixture_foreign_key_session():
    """
    Provide a database session on which SQLite enforces foreign keys.

    SQLite ignores foreign keys by default, so the cascade rules of the schema
    would not run. The PRAGMA is set on every new connection of the engine.

    Yields:
        Session: An active SQLAlchemy session with foreign keys enforced.
    """
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()

#endregion

#region Repository Fixtures

@pytest.fixture(name="repository")
def fixture_repository(session):
    """
    Provide a UserRepository instance using the test database session.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Returns:
        UserRepository: The repository configured for the current test.
    """
    return UserRepository(session)

@pytest.fixture(name="refresh_repository")
def fixture_refresh_repository(session):
    """
    Provide a RefreshTokenRepository instance using the test database session.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Returns:
        RefreshTokenRepository: The repository configured for the current test.
    """
    return RefreshTokenRepository(session)

@pytest.fixture(name="settings_repository")
def fixture_settings_repository(session):
    """
    Provide a SettingsRepository instance using the test database session.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Returns:
        SettingsRepository: The repository configured for the current test.
    """
    return SettingsRepository(session)

#endregion

#region User Fixtures

@pytest.fixture(name="user")
def fixture_user(session):
    """
    Provide a persisted user that can own refresh tokens.

    Args:
        session: The SQLAlchemy session connected to the in-memory test database.

    Returns:
        User: A committed user account.
    """
    user = User(
        email="clinician@example.com",
        password_hash="$2b$12$fakehashvalue",
        full_name="Mario Rossi",
        role=UserRole.CLINICIAN,
    )
    session.add(user)
    session.commit()
    return user

@pytest.fixture(name="make_user")
def fixture_make_user(session):
    """Provide a factory that persists a user with overridable fields."""
    def _make_user(**overrides):
        fields = {
            "email": "clinician@example.com",
            "password_hash": "$2b$12$fakehashvalue",
            "full_name": "Mario Rossi",
            "role": UserRole.CLINICIAN,
        }
        fields.update(overrides)
        user = User(**fields)
        session.add(user)
        session.commit()
        return user
    return _make_user

@pytest.fixture(name="build_user")
def fixture_build_user():
    """
    Provide a reusable User constructor with default test account attributes.

    Unlike the ``make_user`` factory, the returned users are not persisted:
    the tests hand them to the repository.

    Returns:
        partial: A partially configured User constructor requiring only
            the account-specific fields, such as email.
    """
    return partial(
        User,
        password_hash="not-a-real-hash",
        full_name="Test User",
        role=UserRole.CLINICIAN,
    )

@pytest.fixture(name="created_user")
def fixture_created_user(repository, build_user, clinician_email):
    """
    Provide a user account already persisted through the repository.

    Args:
        repository: The repository used to create the test account.
        build_user: The partially configured User constructor.
        clinician_email: Email address of the account.

    Returns:
        User: The persisted test user with generated fields populated.
    """
    return repository.add(build_user(email=clinician_email))

#endregion

#region Constants Fixtures

@pytest.fixture(name="now")
def fixture_now():
    """Provide the reference time used by the controllable clock."""
    return datetime.now(timezone.utc).replace(microsecond=0)

@pytest.fixture(name="password")
def fixture_password():
    """Provide the plaintext password of the test accounts."""
    return "correct-password-1"

@pytest.fixture(name="new_password")
def fixture_new_password():
    """Provide a second valid plaintext password, used to test password changes."""
    return "another-long-password"

@pytest.fixture(name="login_email")
def fixture_login_email():
    """Provide the email of the active clinician used by the login tests."""
    return "mario@example.com"

@pytest.fixture(name="disabled_email")
def fixture_disabled_email():
    """Provide the email of the disabled clinician of the API test client."""
    return "disabled@example.com"

@pytest.fixture(name="admin_email")
def fixture_admin_email():
    """Provide the email of the administrator."""
    return "admin@example.com"

@pytest.fixture(name="clinician_email")
def fixture_clinician_email():
    """Provide the email of the clinician created through the service or the API."""
    return "rossi@example.com"

@pytest.fixture(name="access_token_expires_in")
def fixture_access_token_expires_in():
    """Provide the access token lifetime, in seconds, expected in the token responses.

    Replace the value with the matching ``token_settings`` attribute if
    ``TokenSettings`` exposes the access token lifetime.
    """
    return 15 * 60

@pytest.fixture(name="outdated_hash")
def fixture_outdated_hash(password):
    """
    Provide a valid Argon2 hash of the test password created with weaker parameters.

    The reduced parameters ensure that needs_rehash() detects it during authentication.

    Args:
        password: Plaintext password to hash.

    Returns:
        str: The outdated Argon2 hash.
    """
    return PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(password)

@pytest.fixture(name="token_settings")
def fixture_token_settings():
    """Provide token settings with a valid secret and default lifetimes."""
    return TokenSettings(jwt_secret="a" * MIN_SECRET_LENGTH)

#endregion

#region Time Fixtures

@pytest.fixture(name="clock")
def fixture_clock(now):
    """
    Provide a controllable clock fixed at the reference time.

    Tests can move time forward by changing its return_value.

    Args:
        now: Reference time returned by the clock.

    Returns:
        Mock: The clock callable.
    """
    return Mock(return_value=now)

#endregion

#region Account Fixtures

@pytest.fixture(name="login_user")
def fixture_login_user(repository, build_user, password, login_email):
    """
    Provide a clinician account with a valid password hash for authentication tests.

    Args:
        repository: The repository used to persist the account.
        build_user: The partially configured User constructor.
        password: Plaintext password to hash.
        login_email: Email address of the account.

    Returns:
        User: The persisted account.
    """
    return repository.add(
        build_user(
            email=login_email,
            password_hash=hash_password(password),
            full_name="Mario",
        )
    )

@pytest.fixture(name="admin")
def fixture_admin(repository, build_user, admin_email):
    """
    Provide an administrator account that clinician operations must never reach.

    Args:
        repository: The repository used to persist the account.
        build_user: The partially configured User constructor.
        admin_email: Email address of the account.

    Returns:
        User: The persisted administrator.
    """
    return repository.add(
        build_user(email=admin_email, full_name="Admin", role=UserRole.ADMIN)
    )

#endregion

#region Service Fixtures

@pytest.fixture(name="service")
def fixture_service(repository, refresh_repository, token_settings, clock, login_user):
    """
    Provide an authentication service with a deterministic clock.

    Args:
        repository: The user repository used by the service.
        refresh_repository: The refresh token repository used by the service.
        token_settings: Token settings injected into the service.
        clock: Controllable clock injected into the service.
        login_user: Persisted account required for the service setup.

    Returns:
        AuthService: The service configured for the current test.
    """
    return AuthService(repository, refresh_repository, token_settings, clock=clock)

@pytest.fixture(name="clinician_service")
def fixture_clinician_service(repository, refresh_repository, clock):
    """
    Provide a clinician account service with a deterministic clock.

    Args:
        repository: The user repository used by the service.
        refresh_repository: The refresh token repository used by the service.
        clock: Controllable clock injected into the service.

    Returns:
        ClinicianService: The service configured for the current test.
    """
    return ClinicianService(repository, refresh_repository, clock=clock)

@pytest.fixture(name="clinician")
def fixture_clinician(clinician_service, password, clinician_email):
    """
    Provide a clinician account created through the clinician service.

    Args:
        clinician_service: The service used to create the account.
        password: Plaintext initial password.
        clinician_email: Email address of the account.

    Returns:
        User: The created clinician.
    """
    return clinician_service.create(clinician_email, "Mario Rossi", password)

@pytest.fixture(name="on_revoked")
def fixture_on_revoked():
    """
    Provide a mock callback that records the revocation notices.

    It stands in for the notifier that announces a revocation to the gateway.
    """
    return Mock()

@pytest.fixture(name="notifying_service")
def fixture_notifying_service(repository, refresh_repository, clock, on_revoked):
    """
    Provide a clinician account service that announces every revocation.

    Args:
        repository: The user repository used by the service.
        refresh_repository: The refresh token repository used by the service.
        clock: Controllable clock injected into the service.
        on_revoked: Callback receiving the identifier of each revoked user.

    Returns:
        ClinicianService: The service configured for the current test.
    """
    return ClinicianService(
        repository, refresh_repository, clock=clock, on_revoked=on_revoked
    )

@pytest.fixture(name="retention_service")
def fixture_retention_service(repository, settings_repository, clock):
    """
    Provide a retention service with a deterministic clock.

    Args:
        repository: The user repository used to purge the accounts.
        settings_repository: The settings repository holding the retention period.
        clock: Controllable clock injected into the service.

    Returns:
        RetentionService: The service configured for the current test.
    """
    return RetentionService(repository, settings_repository, clock=clock)

#endregion

#region API Integration Fixtures

@pytest.fixture(name="clinician_password")
def fixture_clinician_password():
    """Provide the initial password used when creating clinicians through the API."""
    return "clinician-password-1"


@pytest.fixture(name="client")
def fixture_client(password, token_settings, login_email, disabled_email, admin_email):
    """
    Provide a test client backed by the real authentication stack and an in-memory database.

    The database is initialized with one active clinician, one disabled clinician
    and one administrator. The application is configured with a dedicated session
    factory and token settings to keep the test environment isolated from
    production configuration.
    """
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    with factory() as db_session:
        repository = UserRepository(db_session)

        repository.add(
            User(
                email=login_email,
                password_hash=hash_password(password),
                full_name="Mario",
                role=UserRole.CLINICIAN,
            )
        )

        disabled = repository.add(
            User(
                email=disabled_email,
                password_hash=hash_password(password),
                full_name="Disabled",
                role=UserRole.CLINICIAN,
            )
        )
        repository.set_active(disabled.user_id, False)

        repository.add(
            User(
                email=admin_email,
                password_hash=hash_password(password),
                full_name="Admin",
                role=UserRole.ADMIN,
            )
        )

    app = FastAPI()
    app.include_router(router)
    app.state.session_factory = factory
    app.state.token_settings = token_settings

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


@pytest.fixture(name="login_body")
def fixture_login_body(client, password, login_email):
    """Log in the active account and provide the JSON body of the response."""
    response = client.post(
        "/api/auth/login",
        json={"email": login_email, "password": password},
    )
    return response.json()


@pytest.fixture(name="bearer")
def fixture_bearer():
    """Provide a factory that builds the Authorization header for an access token."""

    def build(token):
        return {"Authorization": f"Bearer {token}"}

    return build


@pytest.fixture(name="admin_token")
def fixture_admin_token(client, password, admin_email):
    """Log in the administrator and provide the access token."""
    response = client.post(
        "/api/auth/login",
        json={"email": admin_email, "password": password},
    )
    return response.json()["access_token"]


@pytest.fixture(name="admin_headers")
def fixture_admin_headers(admin_token, bearer):
    """Provide the Authorization header of the administrator."""
    return bearer(admin_token)


@pytest.fixture(name="clinician_headers")
def fixture_clinician_headers(login_body, bearer):
    """Provide the Authorization header of a clinician, who has no administration rights."""
    return bearer(login_body["access_token"])


@pytest.fixture(name="admin_id")
def fixture_admin_id(admin_token, token_settings):
    """Provide the identifier of the administrator, read from the access token."""
    return decode_access_token(admin_token, token_settings)["sub"]


@pytest.fixture(name="created_clinician")
def fixture_created_clinician(client, admin_headers, clinician_password, clinician_email):
    """Create a clinician through the API and provide the JSON body of the response."""
    response = client.post(
        "/api/auth/clinicians",
        json={
            "email": clinician_email,
            "full_name": "Mario Rossi",
            "password": clinician_password,
        },
        headers=admin_headers,
    )
    return response.json()

#endregion