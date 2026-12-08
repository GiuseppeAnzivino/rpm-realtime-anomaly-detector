"""BUSINESS LAYER (MODELS PACKAGE)
    Description: Groups the result types returned by the business services of the Auth-Service microservice.
    Responsibility: Re-exports the result types so that callers can import them from a single location.
    Independence: Contains no logic of its own; it only exposes the public interface of the model modules.
"""

from __future__ import annotations # Defer type annotation evaluation

from business.models.login_result import LoginResult

__all__ = [ "LoginResult" ]