import asyncio
import logging
from collections.abc import Awaitable, Callable

from .config import Settings

logger = logging.getLogger(__name__)


async def _check_postgres(settings: Settings) -> bool:
    import asyncpg  # type: ignore[import-untyped]

    connection = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database=settings.postgres_db,
        timeout=3,
        command_timeout=3,
    )
    try:
        await connection.fetchval("SELECT 1")
    finally:
        await connection.close()
    return True


async def _check_neo4j(settings: Settings) -> bool:
    from neo4j import AsyncGraphDatabase

    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_username, settings.neo4j_password.get_secret_value()),
        connection_timeout=3,
        connection_acquisition_timeout=3,
    )
    try:
        await driver.verify_connectivity()
    finally:
        await driver.close()
    return True


async def _check_valkey(settings: Settings) -> bool:
    from redis.asyncio import from_url

    client = from_url(
        f"redis://{settings.valkey_host}:{settings.valkey_port}/0",
        password=settings.valkey_password.get_secret_value(),
        socket_connect_timeout=3,
        socket_timeout=3,
        health_check_interval=15,
    )
    try:
        return bool(await client.ping())
    finally:
        await client.aclose()


async def _safe_check(name: str, check: Callable[[Settings], Awaitable[bool]], settings: Settings) -> bool:
    try:
        return await check(settings)
    except Exception as exc:  # Service details are intentionally not sent to clients.
        logger.warning("Dependency readiness check failed", extra={"dependency": name, "error_type": type(exc).__name__})
        return False


async def check_dependencies(settings: Settings) -> dict[str, bool]:
    names_and_checks: tuple[tuple[str, Callable[[Settings], Awaitable[bool]]], ...] = (
        ("postgres", _check_postgres),
        ("neo4j", _check_neo4j),
        ("valkey", _check_valkey),
    )
    results = await asyncio.gather(
        *(_safe_check(name, check, settings) for name, check in names_and_checks)
    )
    return {name: result for (name, _), result in zip(names_and_checks, results, strict=True)}
