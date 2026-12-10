"""TEST SUITE (AUTHENTICATION SERVICE TESTS)
    Description: Validates the login, refresh and logout workflows, credential verification, account status checks, refresh token rotation and password hash upgrades.
    Responsibility: Ensures successful authentication produces valid access and refresh tokens, invalid credentials and disabled accounts are rejected, refresh tokens are stored hashed, rotated and revoked correctly, and outdated password hashes are upgraded transparently.
    Independence: Isolated service-level tests using an in-memory SQLite database, mocked time and controlled password hashes, without external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from datetime import timedelta
from unittest.mock import Mock

# Third-party testing imports
import pytest

# Business layer
from business.security import verify_password, decode_access_token, hash_refresh_token
from business.services import AuthService
from business.services.auth_service import _DUMMY_HASH
from business.time_utils import ensure_utc

# Data layer
from data.models import RefreshToken
from data.repositories import RefreshTokenRepository

# Application exceptions
from exceptions import AuthenticationError, InvalidCredentialsError, InvalidTokenError

#endregion


#region Login Tests

def test_login_success_returns_a_valid_access_token(
    service, login_user, login_email, password, token_settings, access_token_expires_in, now
):
    """Verify that valid credentials produce an access token with the expected claims and lifetime."""
    result = service.login(login_email, password)

    claims = decode_access_token(result.access_token, token_settings)
    assert claims["sub"] == str(login_user.user_id)
    assert claims["role"] == "clinician"
    assert claims["iat"] == int(now.timestamp())
    assert result.expires_in == access_token_expires_in
    assert result.refresh_token


def test_login_email_is_normalised(service, login_email, password):
    """Verify that login accepts an email address with surrounding whitespace and mixed case."""
    assert service.login(f"  {login_email.upper()} ", password).access_token


def test_login_wrong_password_is_rejected(service, login_email):
    """Verify that incorrect passwords are rejected during authentication."""
    with pytest.raises(InvalidCredentialsError):
        service.login(login_email, "wrong-password")


def test_login_unknown_user_is_rejected(service, password):
    """Verify that login attempts for nonexistent accounts are rejected."""
    with pytest.raises(InvalidCredentialsError):
        service.login("nobody@example.com", password)


def test_login_disabled_account_is_rejected(
    service, repository, login_user, login_email, password
):
    """Verify that inactive accounts cannot authenticate successfully."""
    repository.set_active(login_user.user_id, False)

    with pytest.raises(InvalidCredentialsError):
        service.login(login_email, password)


def test_invalid_credentials_is_an_authentication_error(service, password):
    """Verify that invalid credentials are also classified as authentication errors."""
    with pytest.raises(AuthenticationError):
        service.login("nobody@example.com", password)

def test_login_of_an_unknown_user_still_verifies_a_dummy_hash(
    service, password, monkeypatch
):
    """Verify that an unknown email still triggers a password check against the dummy hash.

        The check keeps the response time similar to a real account, so the timing does
        not reveal which emails are registered.
    """
    verify = Mock(return_value=False)
    monkeypatch.setattr("business.services.auth_service.verify_password", verify)

    with pytest.raises(InvalidCredentialsError):
        service.login("nobody@example.com", password)

    verify.assert_called_once_with(password, _DUMMY_HASH)

#endregion

#region Login Refresh Token Tests

def test_login_stores_only_the_hash_of_the_refresh_token(
    service, refresh_repository, login_user, login_email, password
):
    """Verify that login persists the refresh token hash for the user and never the plaintext token."""
    result = service.login(login_email, password)

    stored = refresh_repository.get_by_hash(hash_refresh_token(result.refresh_token))
    assert stored is not None
    assert stored.user_id == login_user.user_id
    assert stored.token_hash != result.refresh_token


def test_login_refresh_token_expires_after_the_configured_days(
    service, refresh_repository, login_email, password, token_settings, now
):
    """Verify that the stored refresh token expires after the configured number of days."""
    result = service.login(login_email, password)

    stored = refresh_repository.get_by_hash(hash_refresh_token(result.refresh_token))
    assert ensure_utc(stored.expires_at) == now + timedelta(days=token_settings.refresh_token_days)


def test_failed_login_does_not_store_a_refresh_token(service, session, login_email):
    """Verify that a rejected login does not create any refresh token."""
    with pytest.raises(InvalidCredentialsError):
        service.login(login_email, "wrong-password")

    assert session.query(RefreshToken).count() == 0

def test_login_deletes_the_expired_tokens_of_the_user(
    service, refresh_repository, clock, login_email, password, token_settings, now
):
    """Verify that a login removes the expired refresh tokens of that user."""
    first = service.login(login_email, password)
    clock.return_value = now + timedelta(days=token_settings.refresh_token_days + 1)

    service.login(login_email, password)

    assert refresh_repository.get_by_hash(hash_refresh_token(first.refresh_token)) is None

#endregion

#region Refresh Tests

def test_refresh_returns_new_tokens_and_deletes_the_old_one(
    service, refresh_repository, login_user, login_email, password, token_settings,
    access_token_expires_in
):
    """Verify that refreshing issues a new token pair and deletes the presented refresh token."""
    first = service.login(login_email, password)

    second = service.refresh(first.refresh_token)

    old = refresh_repository.get_by_hash(hash_refresh_token(first.refresh_token))
    new = refresh_repository.get_by_hash(hash_refresh_token(second.refresh_token))
    claims = decode_access_token(second.access_token, token_settings)
    assert second.refresh_token != first.refresh_token
    assert second.expires_in == access_token_expires_in
    assert claims["sub"] == str(login_user.user_id)
    assert old is None
    assert new is not None


def test_refresh_token_can_be_used_only_once(service, login_email, password):
    """Verify that a refresh token that has already been rotated is rejected."""
    first = service.login(login_email, password)
    service.refresh(first.refresh_token)

    with pytest.raises(InvalidTokenError):
        service.refresh(first.refresh_token)


def test_refresh_rejects_an_unknown_token(service):
    """Verify that a refresh token that was never issued is rejected."""
    with pytest.raises(InvalidTokenError):
        service.refresh("unknown-token")


def test_refresh_rejects_an_expired_token(
    service, clock, login_email, password, token_settings, now
):
    """Verify that a refresh token is rejected after its expiry time."""
    result = service.login(login_email, password)
    clock.return_value = now + timedelta(days=token_settings.refresh_token_days + 1)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_at_the_exact_expiry_time(
    service, clock, login_email, password, token_settings, now
):
    """Verify that a refresh token is already invalid at the exact instant of its expiry."""
    result = service.login(login_email, password)
    clock.return_value = now + timedelta(days=token_settings.refresh_token_days)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_deleted_by_logout(service, login_email, password):
    """Verify that a refresh token deleted by logout cannot be used to refresh."""
    result = service.login(login_email, password)
    service.logout(result.refresh_token)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_of_a_disabled_user(
    service, repository, login_user, login_email, password
):
    """Verify that the refresh token of a disabled account is rejected."""
    result = service.login(login_email, password)
    repository.set_active(login_user.user_id, False)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_of_a_deleted_user(
    service, repository, login_user, login_email, password
):
    """Verify that the refresh token of a user who no longer exists is rejected."""
    result = service.login(login_email, password)
    repository.remove(login_user.user_id)

    with pytest.raises(InvalidTokenError):
        service.refresh(result.refresh_token)


def test_refresh_rejects_a_token_deleted_by_a_concurrent_request(
    repository, clock, login_user, token_settings, now
):
    """Verify that a refresh fails and issues nothing when another request deletes the token first.

        The refresh token repository is mocked so that the atomic deletion reports
        that the token was already gone after the initial checks passed.
    """
    refresh_tokens = Mock(spec=RefreshTokenRepository)
    refresh_tokens.get_by_hash.return_value = RefreshToken(
        user_id=login_user.user_id,
        token_hash="a" * 64,
        expires_at=now + timedelta(days=1),
    )
    refresh_tokens.delete_by_hash.return_value = False
    service = AuthService(repository, refresh_tokens, token_settings, clock=clock)

    with pytest.raises(InvalidTokenError):
        service.refresh("some-token")

    refresh_tokens.add.assert_not_called()


def test_invalid_refresh_token_is_an_authentication_error(service):
    """Verify that invalid refresh tokens are also classified as authentication errors."""
    with pytest.raises(AuthenticationError):
        service.refresh("unknown-token")

#endregion

#region Logout Tests

def test_logout_deletes_the_refresh_token(
    service, refresh_repository, login_email, password
):
    """Verify that logout deletes the stored refresh token."""
    result = service.login(login_email, password)

    service.logout(result.refresh_token)

    stored = refresh_repository.get_by_hash(hash_refresh_token(result.refresh_token))
    assert stored is None


def test_logout_twice_does_not_raise(service, login_email, password):
    """Verify that logging out twice with the same token is accepted."""
    result = service.login(login_email, password)

    service.logout(result.refresh_token)
    service.logout(result.refresh_token)


def test_logout_with_an_unknown_token_does_not_raise(service):
    """Verify that logging out with a token that does not exist is silently accepted."""
    service.logout("unknown-token")

#endregion

#region Password Hash Upgrade Tests

def test_login_upgrades_an_outdated_hash(
    service, repository, login_user, login_email, password, outdated_hash
):
    """Verify that login upgrades an outdated password hash after successful authentication.

        The original hash uses weaker Argon2 parameters and should be replaced with
        a hash generated using the application's current password hashing configuration.
    """
    repository.set_password_hash(login_user.user_id, outdated_hash)

    service.login(login_email, password)

    updated = repository.get_by_id(login_user.user_id)
    assert updated.password_hash != outdated_hash
    assert verify_password(password, updated.password_hash)


def test_login_keeps_an_up_to_date_hash(
    service, repository, login_user, login_email, password
):
    """Verify that login does not rehash a password that already meets current requirements."""
    original = login_user.password_hash

    service.login(login_email, password)

    assert repository.get_by_id(login_user.user_id).password_hash == original

#endregion