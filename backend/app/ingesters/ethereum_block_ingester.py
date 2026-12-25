"""Persist Ethereum Mainnet blocks with sequential continuity checks."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from app.ingesters.ethereum_rpc import EthereumBlock, EthereumRpcClient

ETHEREUM_MAINNET_CHAIN_ID = 1
_ETHEREUM_INGESTION_LOCK_ID = 728126428


class EthereumBlockIngestionError(RuntimeError):
    """Raised when a block cannot be safely added to the stored chain."""


class EthereumReorgDetected(EthereumBlockIngestionError):
    """Raised when an observed block conflicts with stored canonical history."""


@dataclass(frozen=True, slots=True)
class BlockIngestionResult:
    block: EthereumBlock
    inserted: bool


async def ingest_ethereum_block(
    pool: Any,
    client: EthereumRpcClient,
    block_number: int,
) -> BlockIngestionResult:
    """Fetch and persist one block, enforcing sequential parent continuity."""

    block = await asyncio.to_thread(client.get_block, block_number)

    async with pool.acquire() as connection:
        async with connection.transaction():
            # Serialize writers so concurrent ingestion cannot skip continuity checks.
            await connection.execute(
                "SELECT pg_advisory_xact_lock($1)",
                _ETHEREUM_INGESTION_LOCK_ID,
            )

            existing = await connection.fetchrow(
                """
                SELECT block_hash, parent_hash
                FROM evm_blocks
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block.number,
            )

            if existing is not None:
                if (
                    existing["block_hash"] != block.block_hash
                    or existing["parent_hash"] != block.parent_hash
                ):
                    raise EthereumReorgDetected(
                        f"Stored block {block.number} conflicts with the RPC response"
                    )

                return BlockIngestionResult(block=block, inserted=False)

            latest = await connection.fetchrow(
                """
                SELECT block_number, block_hash
                FROM evm_blocks
                WHERE chain_id = $1
                ORDER BY block_number DESC
                LIMIT 1
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
            )

            if latest is not None:
                expected_number = latest["block_number"] + 1

                if block.number != expected_number:
                    raise EthereumBlockIngestionError(
                        f"Expected block {expected_number}, received {block.number}"
                    )

                if block.parent_hash != latest["block_hash"]:
                    raise EthereumReorgDetected(
                        f"Block {block.number} does not extend the stored chain"
                    )

            await connection.execute(
                """
                INSERT INTO evm_blocks (
                    chain_id,
                    block_number,
                    block_hash,
                    parent_hash
                )
                VALUES ($1, $2, $3, $4)
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block.number,
                block.block_hash,
                block.parent_hash,
            )

    return BlockIngestionResult(block=block, inserted=True)
