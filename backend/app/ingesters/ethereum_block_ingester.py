"""Persist Ethereum Mainnet blocks with sequential continuity and reorg recovery."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from app.ingesters.ethereum_rpc import EthereumBlock, EthereumRpcClient

ETHEREUM_MAINNET_CHAIN_ID = 1
_ETHEREUM_INGESTION_LOCK_ID = 8_214_001


class EthereumBlockIngestionError(RuntimeError):
    """Raised when a block cannot be safely added to the stored chain."""


class EthereumReorgDetected(EthereumBlockIngestionError):
    """Raised when an observed block conflicts with stored canonical history."""


class EthereumReorgRecoveryError(EthereumReorgDetected):
    """Raised when a reorganization cannot be recovered safely."""


@dataclass(frozen=True, slots=True)
class BlockIngestionResult:
    block: EthereumBlock
    inserted: bool


@dataclass(frozen=True, slots=True)
class ReorgRecoveryResult:
    common_ancestor: int
    removed_blocks: int
    inserted_blocks: int


async def ingest_ethereum_block(
    pool: Any,
    client: EthereumRpcClient,
    block_number: int,
) -> BlockIngestionResult:
    """Fetch and persist one block, enforcing sequential parent continuity."""

    block = await asyncio.to_thread(client.get_block, block_number)

    async with pool.acquire() as connection:
        async with connection.transaction():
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


async def recover_ethereum_reorg(
    pool: Any,
    client: EthereumRpcClient,
    target_block_number: int,
    max_reorg_depth: int,
) -> ReorgRecoveryResult:
    """Replace a conflicting stored suffix after validating the canonical RPC chain."""

    if isinstance(max_reorg_depth, bool) or max_reorg_depth < 1:
        raise ValueError("Maximum reorganization depth must be at least one")

    async with pool.acquire() as connection:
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
        minimum_block = await connection.fetchval(
            """
            SELECT MIN(block_number)
            FROM evm_blocks
            WHERE chain_id = $1
            """,
            ETHEREUM_MAINNET_CHAIN_ID,
        )

    if latest is None or minimum_block is None:
        raise EthereumReorgRecoveryError(
            "Cannot recover a reorganization because no stored chain exists"
        )

    latest_number = latest["block_number"]
    latest_hash = latest["block_hash"]

    if target_block_number < latest_number:
        raise EthereumReorgRecoveryError(
            "Recovery target is below the latest stored block"
        )

    search_floor = max(minimum_block, latest_number - max_reorg_depth)
    common_ancestor = None

    for number in range(latest_number, search_floor - 1, -1):
        async with pool.acquire() as connection:
            stored = await connection.fetchrow(
                """
                SELECT block_hash
                FROM evm_blocks
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                number,
            )

        if stored is None:
            continue

        remote = await asyncio.to_thread(client.get_block, number)

        if stored["block_hash"] == remote.block_hash:
            common_ancestor = remote
            break

    if common_ancestor is None:
        raise EthereumReorgRecoveryError(
            f"No common ancestor found within {max_reorg_depth} blocks. "
            "Manual recovery is required."
        )

    replacement_blocks = []
    expected_parent_hash = common_ancestor.block_hash

    for number in range(common_ancestor.number + 1, target_block_number + 1):
        block = await asyncio.to_thread(client.get_block, number)

        if block.parent_hash != expected_parent_hash:
            raise EthereumReorgRecoveryError(
                f"RPC chain is inconsistent at block {number}; no database changes were made"
            )

        replacement_blocks.append(block)
        expected_parent_hash = block.block_hash

    async with pool.acquire() as connection:
        async with connection.transaction():
            await connection.execute(
                "SELECT pg_advisory_xact_lock($1)",
                _ETHEREUM_INGESTION_LOCK_ID,
            )

            current_latest = await connection.fetchrow(
                """
                SELECT block_number, block_hash
                FROM evm_blocks
                WHERE chain_id = $1
                ORDER BY block_number DESC
                LIMIT 1
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
            )

            current_ancestor = await connection.fetchrow(
                """
                SELECT block_hash
                FROM evm_blocks
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                common_ancestor.number,
            )

            if (
                current_latest is None
                or current_latest["block_number"] != latest_number
                or current_latest["block_hash"] != latest_hash
                or current_ancestor is None
                or current_ancestor["block_hash"] != common_ancestor.block_hash
            ):
                raise EthereumReorgRecoveryError(
                    "Stored chain changed during recovery. No database changes were made."
                )

            await connection.execute(
                """
                DELETE FROM evm_blocks
                WHERE chain_id = $1 AND block_number > $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                common_ancestor.number,
            )

            for block in replacement_blocks:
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

    return ReorgRecoveryResult(
        common_ancestor=common_ancestor.number,
        removed_blocks=latest_number - common_ancestor.number,
        inserted_blocks=len(replacement_blocks),
    )
