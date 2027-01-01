"""API LAYER (ROUTES PACKAGE)
    Description: Endpoints of the Ingestion-Service API.
    Responsibility: Aggregates public routers under /api/ingestion and exports internal routers.
    Independence: Delegates the logic to the business layer.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
from fastapi import APIRouter

# Api layer
from api.routes.assignment import router as assignments_router
from api.routes.ingestion import router as ingestion_router
from api.routes.internal import router as internal_router
from api.routes.patients import router as patients_router
from api.routes.records import router as records_router

# endregion

router = APIRouter(prefix="/api/ingestion", tags=["ingestion"])
router.include_router(assignments_router)
router.include_router(ingestion_router)
router.include_router(patients_router)
router.include_router(records_router)

__all__ = [
    "router",
    "assignments_router",
    "ingestion_router",
    "internal_router",
    "patients_router",
    "records_router",
]