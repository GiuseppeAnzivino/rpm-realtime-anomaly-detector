"""MAIN (GATEWAY-SERVICE APPLICATION)
    Description: Application factory and ASGI entry point for the Gateway-Service microservice.
    Responsibility: Initializes shared runtime resources, configures CORS middleware, registers API routers, and exposes the FastAPI app instance.
    Independence: Coordinates application wiring across API, configuration, and business modules without embedding domain or transport routing rules directly.
"""

from __future__ import annotations

#region Import

# Standard library
from contextlib import asynccontextmanager

# Third party
import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# API layer
from api import proxy, ws, internal

# Configuration layer
from config import Settings, load_settings

# Business layer
from business.services import IngestionStreamHub, RevokedUsers

# Integration layer
from integration import IngestionStreamClient

#endregion

#region Application Factory

def create_app(settings: Settings | None = None, transport=None) -> FastAPI:
    """Create and configure the Gateway-Service FastAPI application instance.

    `transport` lets tests replace the real network with a fake one.

    Args:
        settings: Optional pre-built runtime configuration; loaded from the environment if omitted.
        transport: Optional HTTP transport passed to `httpx.AsyncClient` for testing or custom routing.

    Returns:
        Configured FastAPI application instance with middleware, routers, and lifespan state attached.

    Raises:
        RuntimeError: Propagated from `load_settings` if required environment variables such as `JWT_SECRET` are missing or invalid.
        ValueError: Propagated from `load_settings` if configuration values cannot be parsed.
    """
    settings = settings or load_settings()
    ingestion_base_url = settings.routes.get("/api/ingestion", "")

    stream_hub: IngestionStreamHub | None = None
    if ingestion_base_url:
        stream_client = IngestionStreamClient(
            base_url=ingestion_base_url,
            internal_api_key=settings.ingestion_internal_api_key,
        )
        stream_hub = IngestionStreamHub(client=stream_client)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Share a single AsyncClient across the application lifetime so connection pooling is reused
        async with httpx.AsyncClient(timeout=settings.timeout, transport=transport) as client:
            app.state.http_client = client
            try:
                yield
            finally:
                if app.state.ingestion_stream_hub is not None:
                    await app.state.ingestion_stream_hub.close()

    app = FastAPI(title="RPM Gateway", lifespan=lifespan)
    app.state.settings = settings
    app.state.ws_manager = ws.ConnectionManager()
    app.state.revoked_users = RevokedUsers(ttl_seconds=settings.access_token_ttl)
    app.state.ingestion_stream_hub = stream_hub

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health():
        """Return a simple health check payload indicating the service is up.

        Args:
            None.

        Returns:
            Dictionary containing `{"status": "ok"}`.

        Raises:
            None.
        """
        return {"status": "ok"}

    app.include_router(internal.router)
    app.include_router(proxy.router)
    app.include_router(ws.router)
    return app

#endregion

#region ASGI Entry Point

app = create_app()

#endregion