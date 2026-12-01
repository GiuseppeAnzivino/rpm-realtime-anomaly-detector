"""DATA ACCESS LAYER (REPOSITORIES PACKAGE)
    Description: Groups the repositories of the Auth-Service microservice, one module per persistent entity.
    Responsibility: Re-exports the repository classes so that callers can import them from a single location.
    Independence: Contains no logic of its own; it only exposes the public interface of the repository modules.
"""

from data.repositories.refresh_token_repository import RefreshTokenRepository
from data.repositories.settings_repository import SettingsRepository
from data.repositories.user_repository import UserRepository


__all__ = [ "RefreshTokenRepository", "SettingsRepository", "UserRepository" ]