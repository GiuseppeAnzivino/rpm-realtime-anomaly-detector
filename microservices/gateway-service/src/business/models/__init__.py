"""BUSINESS LAYER (MODELS PACKAGE)
    Description: Business models of the Gateway-Service microservice.
    Responsibility: Re-exports the caller identity.
    Independence: Plain dataclasses, no dependency on other layers.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Business layer
from business.models.caller import Caller

#endregion

__all__ = ["Caller"]