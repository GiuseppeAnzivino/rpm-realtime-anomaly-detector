"""INTEGRATION LAYER (PACKAGE)
    Description: Integration of the Ingestion-Service with external resources.
    Responsibility: Re-exports the WFDB dataset catalog.
    Independence: Depends on the business models, the application exceptions and the wfdb library.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Integration layer
from integration.wfdb_dataset_catalog import WfdbDatasetCatalog

#endregion

__all__ = ["WfdbDatasetCatalog"]