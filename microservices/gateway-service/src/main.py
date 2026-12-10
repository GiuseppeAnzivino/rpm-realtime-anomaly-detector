from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import proxy, ws, internal
from config import Settings, load_settings

from business.revocations import RevokedUsers


def create_app(settings: Settings | None = None, transport=None) -> FastAPI:
    """`transport` lets tests replace the real network with a fake one."""
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(timeout=settings.timeout, transport=transport) as client:
            app.state.http_client = client
            yield

    app = FastAPI(title="RPM Gateway", lifespan=lifespan)
    app.state.settings = settings
    app.state.ws_manager = ws.ConnectionManager()
    app.state.revoked_users = RevokedUsers(ttl_seconds=settings.access_token_ttl)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    app.include_router(internal.router)
    app.include_router(proxy.router)
    app.include_router(ws.router)
    return app


app = create_app()