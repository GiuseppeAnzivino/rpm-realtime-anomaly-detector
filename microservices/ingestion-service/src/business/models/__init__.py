"""BUSINESS LAYER (MODELS PACKAGE)
    Description: Business models of the Ingestion-Service microservice.
    Responsibility: Re-exports the value objects that describe the dataset records.
    Independence: Plain dataclasses, no dependency on other layers.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Business layer
from business.models.dataset import DatasetRecord, SignalInfo

#endregion

__all__ = ["DatasetRecord", "SignalInfo"]