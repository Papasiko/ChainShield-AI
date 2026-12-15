from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chains import router as chains_router
from app.api.ethereum import router as ethereum_router
from app.api.screening import router as screening_router
from app.api.system import router as system_router
from app.api.tron import router as tron_router
from app.core.config import Settings, get_settings
from app.db.pool import create_postgres_pool
from app.db.schema import initialize_schema


def create_app(settings: Settings | None = None, db_pool: Any | None = None) -> FastAPI:
    active_settings = settings or get_settings()
    injected_pool = db_pool

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        pool = injected_pool
        owns_pool = pool is None
        if pool is None:
            pool = await create_postgres_pool(active_settings)
        try:
            if owns_pool:
                await initialize_schema(pool)
            application.state.db_pool = pool
            yield
        finally:
            if owns_pool:
                await pool.close()

    application = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        summary="Local-first multi-chain wallet screening and issuer-status checks API.",
        docs_url="/docs" if active_settings.app_env != "production" else None,
        redoc_url="/redoc" if active_settings.app_env != "production" else None,
        lifespan=lifespan,
    )
    application.state.settings = active_settings
    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        max_age=600,
    )
    application.include_router(system_router)
    application.include_router(chains_router)
    application.include_router(screening_router)
    application.include_router(tron_router)
    application.include_router(ethereum_router)
    return application


app = create_app()
