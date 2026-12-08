""" PRESENTATION LAYER (API ROUTES)
    Description: Central entrypoint for the Auth-Service API routes.
    Responsibility: Aggregates the authentication, clinician account and retention routers under a shared URL prefix and OpenAPI tag.
    Independence: Exposes the individual route modules through a unified router interface.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from fastapi import APIRouter

from .auth import router as auth_router
from .clinicians import router as clinicians_router
from .retention import router as retention_router

#endregion

router = APIRouter(prefix="/api/auth", tags=["auth"])

router.include_router(auth_router)
router.include_router(clinicians_router)
router.include_router(retention_router)