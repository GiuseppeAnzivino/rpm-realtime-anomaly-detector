"""PRESENTATION LAYER (APPLICATION ENTRY POINT)
    Description: FastAPI application of the Ingestion-Service microservice.
    Responsibility: Creates the application and exposes the health endpoint used by the container healthcheck.
    Independence: No business or data logic yet; routers are registered here as they are added.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from fastapi import FastAPI

#endregion

app = FastAPI(title="Ingestion Service")

#region Health Endpoint

@app.get("/health")
def health() -> dict[str, str]:
    """Report that the service is running."""
    return {"status": "ok"}

#endregion