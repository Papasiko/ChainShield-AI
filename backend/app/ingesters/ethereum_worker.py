"""Background worker for Ethereum Mainnet block ingestion."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.core.config import Settings
from app.ingesters.ethereum_block_ingester import (
    ETHEREUM_MAINNET_CHAIN_ID,
    EthereumBlockIngestionError,
    EthereumReorgDetected,
    ingest_ethereum_block,
)
from app.ingesters.ethereum_rpc import EthereumRpcClient, EthereumRpcError

logger = logging.getLogger(__name__)


async def _wait_or_stop(stop_event: asyncio.Event, seconds: float) -> bool:
    """Wait for the polling interval or return early when shutdown is requested."""
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=seconds)
        return True
    except TimeoutError:
        return stop_event.is_set()


async def run_ethereum_ingestion_worker(
    pool: Any,
    settings: Settings,
    stop_event: asyncio.Event,
) -> None:
    """Continuously ingest confirmed Ethereum blocks until shutdown."""

    client = EthereumRpcClient(
        settings.ethereum_rpc_url,
        settings.ethereum_rpc_timeout_seconds,
    )

    logger.info(
        "Ethereum ingestion worker started (confirmations=%s, poll=%ss)",
        settings.ethereum_ingestion_confirmations,
        settings.ethereum_ingestion_poll_seconds,
    )

    warned_missing_start_block = False

    while not stop_event.is_set():
        try:
            head = await asyncio.to_thread(client.get_block_number)

            async with pool.acquire() as connection:
                latest_block = await connection.fetchval(
                    """
                    SELECT MAX(block_number)
                    FROM evm_blocks
                    WHERE chain_id = $1
                    """,
                    ETHEREUM_MAINNET_CHAIN_ID,
                )

            if latest_block is None:
                next_block = settings.ethereum_ingestion_start_block

                if next_block is None:
                    if not warned_missing_start_block:
                        logger.warning(
                            "Ethereum ingestion is enabled, but the database is "
                            "empty and ETHEREUM_INGESTION_START_BLOCK is not set. "
                            "Waiting without ingesting blocks."
                        )
                        warned_missing_start_block = True

                    if await _wait_or_stop(
                        stop_event,
                        settings.ethereum_ingestion_poll_seconds,
                    ):
                        break
                    continue
            else:
                next_block = latest_block + 1

            safe_head = head - settings.ethereum_ingestion_confirmations

            while next_block <= safe_head and not stop_event.is_set():
                result = await ingest_ethereum_block(
                    pool,
                    client,
                    next_block,
                )

                logger.info(
                    "Ethereum block %s: %s",
                    result.block.number,
                    "INSERTED" if result.inserted else "ALREADY EXISTS",
                )
                next_block += 1

        except EthereumReorgDetected:
            logger.exception(
                "Ethereum ingestion stopped because a chain reorganization "
                "was detected. Manual recovery is required."
            )
            return

        except EthereumBlockIngestionError:
            logger.exception(
                "Ethereum ingestion stopped because block continuity "
                "could not be verified."
            )
            return

        except EthereumRpcError:
            logger.exception(
                "Ethereum RPC request failed. Retrying after the polling interval."
            )

        except asyncio.CancelledError:
            logger.info("Ethereum ingestion worker was cancelled.")
            raise

        except Exception:
            logger.exception(
                "Unexpected Ethereum ingestion worker error. Retrying."
            )

        if await _wait_or_stop(
            stop_event,
            settings.ethereum_ingestion_poll_seconds,
        ):
            break

    logger.info("Ethereum ingestion worker stopped.")
