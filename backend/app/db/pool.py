"""Creation of the PostgreSQL connection pool."""

from typing import Any

from app.core.config import Settings


async def create_postgres_pool(settings: Settings) -> Any:
    # Import lazily so isolated API tests do not require a live database driver.
    import asyncpg  # type: ignore[import-untyped]

    return await asyncpg.create_pool(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database=settings.postgres_db,
        min_size=1,
        max_size=8,
        command_timeout=10,
        timeout=5,
    )
