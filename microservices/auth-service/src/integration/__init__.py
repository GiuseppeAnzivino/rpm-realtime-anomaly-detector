"""INTEGRATION LAYER PACKAGE
    Description: Entry point for external service integrations of the Auth-Service microservice.
    Responsibility: Re-exports integration clients so that callers can import them from a single location.
    Independence: Exposes integration classes without adding extra side effects at import time.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from integration.gateway_notifier import GatewayNotifier

#endregion

__all__ = [
    "GatewayNotifier",
]