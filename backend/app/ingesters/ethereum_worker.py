"""Background worker for Ethereum block and transaction ingestion."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.core.config import Settings
from app.ingesters.ethereum_block_ingester import (
    ETHEREUM_MAINNET_CHAIN_ID,
    EthereumBlockIngestionError,
    EthereumReorgDetected,
    EthereumReorgRecoveryError,
    ingest_ethereum_block,
    recover_ethereum_reorg,
)
from app.ingesters.ethereum_rpc import EthereumRpcClient, EthereumRpcError
from app.ingesters.ethereum_transaction_ingester import (
    EthereumTransactionIngestionError,
    ingest_ethereum_block_transactions,
)

logger = logging.getLogger(__name__)

_TRANSACTION_INGESTION_BATCH_SIZE = 64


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
    """Continuously ingest confirmed Ethereum blocks and their transaction data."""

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

            # First persist sequential block headers and recover any detected reorg.
            while next_block <= safe_head and not stop_event.is_set():
                block_result = await ingest_ethereum_block(
                    pool,
                    client,
                    next_block,
                )

                logger.info(
                    "Ethereum block %s header: %s",
                    block_result.block.number,
                    "INSERTED" if block_result.inserted else "ALREADY EXISTS",
                )
                next_block += 1

            # Then process stored canonical blocks whose transaction data is incomplete.
            while not stop_event.is_set():
                async with pool.acquire() as connection:
                    pending_blocks = await connection.fetch(
                        """
                        SELECT block_number
                        FROM evm_blocks
                        WHERE chain_id = $1
                          AND block_number <= $2
                          AND transactions_ingested_at IS NULL
                        ORDER BY block_number ASC
                        LIMIT $3
                        """,
                        ETHEREUM_MAINNET_CHAIN_ID,
                        safe_head,
                        _TRANSACTION_INGESTION_BATCH_SIZE,
                    )

                if not pending_blocks:
                    break

                for pending in pending_blocks:
                    if stop_event.is_set():
                        break

                    block_number = pending["block_number"]
                    transaction_result = await ingest_ethereum_block_transactions(
                        pool,
                        client,
                        block_number,
                    )

                    logger.info(
                        "Ethereum block %s transaction data: transactions=%s, "
                        "receipts=%s, logs=%s, ERC20 transfers=%s, already_ingested=%s",
                        transaction_result.block_number,
                        transaction_result.transaction_count,
                        transaction_result.receipt_count,
                        transaction_result.log_count,
                        transaction_result.erc20_transfer_count,
                        transaction_result.already_ingested,
                    )

        except EthereumReorgDetected:
            logger.warning(
                "Ethereum chain reorganization detected. "
                "Attempting bounded recovery."
            )

            try:
                recovery_result = await recover_ethereum_reorg(
                    pool,
                    client,
                    target_block_number=safe_head,
                    max_reorg_depth=settings.ethereum_ingestion_max_reorg_depth,
                )
                logger.warning(
                    "Ethereum reorganization recovered: ancestor=%s, "
                    "removed=%s, inserted=%s",
                    recovery_result.common_ancestor,
                    recovery_result.removed_blocks,
                    recovery_result.inserted_blocks,
                )
            except EthereumReorgRecoveryError:
                logger.exception(
                    "Ethereum reorganization could not be recovered safely. "
                    "Manual intervention is required."
                )
                return
            except EthereumRpcError:
                logger.exception(
                    "RPC failure during Ethereum reorganization recovery. Retrying."
                )
            except asyncio.CancelledError:
                logger.info("Ethereum ingestion worker was cancelled during recovery.")
                raise
            except Exception:
                logger.exception(
                    "Unexpected Ethereum reorganization recovery error. Retrying."
                )

        except EthereumBlockIngestionError:
            logger.exception(
                "Ethereum ingestion stopped because block continuity "
                "could not be verified."
            )
            return

        except EthereumTransactionIngestionError:
            logger.exception(
                "Ethereum transaction ingestion stopped because persisted or "
                "RPC transaction data failed validation."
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
