"""API LAYER (ROUTES PACKAGE)
    Description: Endpoints of the Ingestion-Service API.
    Responsibility: Re-exports the routers to be registered by the application.
    Independence: Delegates the logic to the business layer.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Api layer
from api.routes.patients import router as patients_router
from api.routes.records import router as records_router

#endregion

__all__ = ["patients_router", "records_router"]