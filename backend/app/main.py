import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chains import router as chains_router
from app.api.ethereum import router as ethereum_router
from app.api.ethereum_data import router as ethereum_data_router
from app.api.screening import router as screening_router
from app.api.system import router as system_router
from app.api.tron import router as tron_router
from app.core.config import Settings, get_settings
from app.db.pool import create_postgres_pool
from app.db.schema import initialize_schema
from app.ingesters.ethereum_worker import run_ethereum_ingestion_worker


def create_app(settings: Settings | None = None, db_pool: Any | None = None) -> FastAPI:
    active_settings = settings or get_settings()
    injected_pool = db_pool

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        pool = injected_pool
        owns_pool = pool is None
        worker_stop_event: asyncio.Event | None = None
        worker_task: asyncio.Task[None] | None = None

        if pool is None:
            pool = await create_postgres_pool(active_settings)

        try:
            if owns_pool:
                await initialize_schema(pool)

            application.state.db_pool = pool

            if active_settings.ethereum_ingestion_enabled:
                worker_stop_event = asyncio.Event()
                worker_task = asyncio.create_task(
                    run_ethereum_ingestion_worker(
                        pool,
                        active_settings,
                        worker_stop_event,
                    ),
                    name="ethereum-ingestion-worker",
                )
                application.state.ethereum_ingestion_task = worker_task

            yield

        finally:
            if worker_stop_event is not None:
                worker_stop_event.set()

            if worker_task is not None:
                shutdown_timeout = (
                    active_settings.ethereum_rpc_timeout_seconds
                    + active_settings.ethereum_ingestion_poll_seconds
                    + 5
                )
                try:
                    await asyncio.wait_for(
                        worker_task,
                        timeout=shutdown_timeout,
                    )
                except TimeoutError:
                    worker_task.cancel()
                    try:
                        await worker_task
                    except asyncio.CancelledError:
                        pass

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
    application.include_router(ethereum_data_router)
    return application


app = create_app()
