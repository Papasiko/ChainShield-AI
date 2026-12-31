"""Persist Ethereum transactions, receipts, logs, and ERC-20 transfers."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from app.ingesters.ethereum_block_ingester import EthereumReorgDetected
from app.ingesters.ethereum_rpc import (
    EthereumBlock,
    EthereumLog,
    EthereumRpcClient,
    EthereumTransaction,
    EthereumTransactionReceipt,
)

ETHEREUM_MAINNET_CHAIN_ID = 1
ETHEREUM_INGESTION_LOCK_ID = 8_214_001
ERC20_TRANSFER_TOPIC = (
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
)


class EthereumTransactionIngestionError(RuntimeError):
    """Raised when a block's transaction data cannot be safely persisted."""


@dataclass(frozen=True, slots=True)
class BlockTransactionIngestionResult:
    block_number: int
    transaction_count: int
    receipt_count: int
    log_count: int
    erc20_transfer_count: int
    already_ingested: bool


def _decode_erc20_transfer(
    log: EthereumLog,
) -> tuple[str, str, int] | None:
    """Decode a standard ERC-20 Transfer event; ignore non-ERC-20 log shapes."""
    if not log.topics or log.topics[0] != ERC20_TRANSFER_TOPIC:
        return None

    # ERC-721 Transfer events have four topics, so they are not ERC-20 transfers.
    if len(log.topics) == 4:
        return None
    if len(log.topics) != 3:
        raise EthereumTransactionIngestionError(
            "Transfer event has an invalid number of indexed parameters"
        )

    from_topic, to_topic = log.topics[1], log.topics[2]
    zero_prefix = "0x" + "0" * 24

    if not from_topic.startswith(zero_prefix) or not to_topic.startswith(zero_prefix):
        raise EthereumTransactionIngestionError(
            "Transfer event contains an invalid indexed address"
        )

    if len(log.data) != 66:
        raise EthereumTransactionIngestionError(
            "ERC-20 Transfer event must contain exactly one uint256 data word"
        )

    return (
        "0x" + from_topic[-40:],
        "0x" + to_topic[-40:],
        int(log.data, 16),
    )


def _validate_block_receipts(
    block: EthereumBlock,
    receipts: tuple[EthereumTransactionReceipt, ...],
) -> None:
    """Ensure every receipt belongs to exactly one transaction in the fetched block."""
    if len(receipts) != len(block.transactions):
        raise EthereumTransactionIngestionError(
            "RPC returned an incomplete set of transaction receipts"
        )

    seen_log_indexes: set[int] = set()

    for expected_index, (transaction, receipt) in enumerate(
        zip(block.transactions, receipts, strict=True)
    ):
        if transaction.transaction_index != expected_index:
            raise EthereumTransactionIngestionError(
                "Block transactions are not ordered by transaction index"
            )

        if (
            receipt.tx_hash != transaction.tx_hash
            or receipt.block_number != block.number
            or receipt.block_hash != block.block_hash
            or receipt.transaction_index != transaction.transaction_index
        ):
            raise EthereumTransactionIngestionError(
                f"Receipt does not match transaction {transaction.tx_hash}"
            )

        for log in receipt.logs:
            if (
                log.tx_hash != transaction.tx_hash
                or log.block_number != block.number
                or log.block_hash != block.block_hash
                or log.transaction_index != transaction.transaction_index
            ):
                raise EthereumTransactionIngestionError(
                    "Receipt contains a log from a different transaction or block"
                )

            if log.removed:
                raise EthereumTransactionIngestionError(
                    "RPC returned a removed log in a canonical transaction receipt"
                )

            if log.log_index in seen_log_indexes:
                raise EthereumTransactionIngestionError(
                    "Block contains duplicate log indexes"
                )
            seen_log_indexes.add(log.log_index)



def _assert_rows_match(
    table_name: str,
    expected_rows: list[tuple[Any, ...]],
    actual_rows: list[tuple[Any, ...]],
    key_indexes: tuple[int, ...],
) -> None:
    """Reject missing, unexpected, duplicate, or conflicting persisted rows."""

    def make_key(row: tuple[Any, ...]) -> tuple[Any, ...]:
        return tuple(row[index] for index in key_indexes)

    expected: dict[tuple[Any, ...], tuple[Any, ...]] = {}
    for row in expected_rows:
        key = make_key(row)
        if key in expected:
            raise EthereumTransactionIngestionError(
                f"Duplicate expected row detected in {table_name}"
            )
        expected[key] = row

    actual: dict[tuple[Any, ...], tuple[Any, ...]] = {}
    for row in actual_rows:
        key = make_key(row)
        if key in actual:
            raise EthereumTransactionIngestionError(
                f"Duplicate persisted row detected in {table_name}"
            )
        actual[key] = tuple(row)

    if expected != actual:
        raise EthereumTransactionIngestionError(
            f"Persisted data conflict detected in {table_name}"
        )


async def _fetch_receipt(
    client: EthereumRpcClient,
    transaction: EthereumTransaction,
    semaphore: asyncio.Semaphore,
) -> EthereumTransactionReceipt:
    async with semaphore:
        return await asyncio.to_thread(
            client.get_transaction_receipt,
            transaction.tx_hash,
            verify_mainnet=False,
        )


async def ingest_ethereum_block_transactions(
    pool: Any,
    client: EthereumRpcClient,
    block_number: int,
    receipt_concurrency: int = 8,
) -> BlockTransactionIngestionResult:
    """Fetch and atomically persist all transactions and receipts for a stored block."""
    if isinstance(block_number, bool) or not isinstance(block_number, int) or block_number < 0:
        raise ValueError("Block number must be a non-negative integer")
    if (
        isinstance(receipt_concurrency, bool)
        or not isinstance(receipt_concurrency, int)
        or not 1 <= receipt_concurrency <= 32
    ):
        raise ValueError("Receipt concurrency must be between 1 and 32")

    block = await asyncio.to_thread(client.get_block_with_transactions, block_number)

    semaphore = asyncio.Semaphore(receipt_concurrency)
    receipt_tasks = [
        _fetch_receipt(client, transaction, semaphore)
        for transaction in block.transactions
    ]
    receipts = tuple(await asyncio.gather(*receipt_tasks))

    _validate_block_receipts(block, receipts)

    log_rows = []
    transfer_rows = []

    for receipt in receipts:
        for log in receipt.logs:
            log_rows.append(
                (
                    ETHEREUM_MAINNET_CHAIN_ID,
                    log.tx_hash,
                    log.log_index,
                    log.block_number,
                    log.block_hash,
                    log.transaction_index,
                    log.contract_address,
                    list(log.topics),
                    log.data,
                    log.removed,
                )
            )

            decoded = _decode_erc20_transfer(log)
            if decoded is not None:
                from_address, to_address, amount_raw = decoded
                transfer_rows.append(
                    (
                        ETHEREUM_MAINNET_CHAIN_ID,
                        log.tx_hash,
                        log.log_index,
                        log.block_number,
                        log.block_hash,
                        log.contract_address,
                        from_address,
                        to_address,
                        amount_raw,
                    )
                )

    transaction_rows = [
        (
            ETHEREUM_MAINNET_CHAIN_ID,
            transaction.tx_hash,
            transaction.block_number,
            transaction.block_hash,
            transaction.transaction_index,
            transaction.from_address,
            transaction.to_address,
            transaction.nonce,
            transaction.gas_limit,
            transaction.value_raw,
            transaction.input_data,
        )
        for transaction in block.transactions
    ]

    receipt_rows = [
        (
            ETHEREUM_MAINNET_CHAIN_ID,
            receipt.tx_hash,
            receipt.block_number,
            receipt.block_hash,
            receipt.transaction_index,
            receipt.status,
            receipt.gas_used,
            receipt.cumulative_gas_used,
            receipt.effective_gas_price,
            receipt.contract_address,
        )
        for receipt in receipts
    ]

    async with pool.acquire() as connection:
        async with connection.transaction():
            await connection.execute(
                "SELECT pg_advisory_xact_lock($1)",
                ETHEREUM_INGESTION_LOCK_ID,
            )

            stored_block = await connection.fetchrow(
                """
                SELECT block_hash, transactions_ingested_at
                FROM evm_blocks
                WHERE chain_id = $1 AND block_number = $2
                FOR UPDATE
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block_number,
            )

            if stored_block is None:
                raise EthereumTransactionIngestionError(
                    f"Block {block_number} is not stored; ingest its header first"
                )

            if stored_block["block_hash"] != block.block_hash:
                raise EthereumReorgDetected(
                    f"RPC block {block_number} no longer matches the stored canonical block"
                )

            if stored_block["transactions_ingested_at"] is not None:
                return BlockTransactionIngestionResult(
                    block_number=block_number,
                    transaction_count=len(transaction_rows),
                    receipt_count=len(receipt_rows),
                    log_count=len(log_rows),
                    erc20_transfer_count=len(transfer_rows),
                    already_ingested=True,
                )

            if transaction_rows:
                await connection.executemany(
                    """
                    INSERT INTO evm_transactions (
                        chain_id, tx_hash, block_number, block_hash,
                        transaction_index, from_address, to_address,
                        nonce, gas_limit, value_raw, input_data
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    ON CONFLICT (chain_id, tx_hash) DO NOTHING
                    """,
                    transaction_rows,
                )

            if receipt_rows:
                await connection.executemany(
                    """
                    INSERT INTO evm_transaction_receipts (
                        chain_id, tx_hash, block_number, block_hash,
                        transaction_index, status, gas_used,
                        cumulative_gas_used, effective_gas_price, contract_address
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    ON CONFLICT (chain_id, tx_hash) DO NOTHING
                    """,
                    receipt_rows,
                )

            if log_rows:
                await connection.executemany(
                    """
                    INSERT INTO evm_logs (
                        chain_id, tx_hash, log_index, block_number, block_hash,
                        transaction_index, contract_address, topics, data, removed
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    ON CONFLICT (chain_id, tx_hash, log_index) DO NOTHING
                    """,
                    log_rows,
                )

            if transfer_rows:
                await connection.executemany(
                    """
                    INSERT INTO evm_token_transfers (
                        chain_id, tx_hash, log_index, block_number, block_hash,
                        token_address, from_address, to_address, amount_raw
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    ON CONFLICT (chain_id, tx_hash, log_index) DO NOTHING
                    """,
                    transfer_rows,
                )

            persisted_transactions = await connection.fetch(
                """
                SELECT chain_id, tx_hash, block_number, block_hash,
                       transaction_index, from_address, to_address, nonce,
                       gas_limit, value_raw, input_data
                FROM evm_transactions
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block_number,
            )
            _assert_rows_match(
                "evm_transactions", transaction_rows,
                persisted_transactions, (1,),
            )

            persisted_receipts = await connection.fetch(
                """
                SELECT chain_id, tx_hash, block_number, block_hash,
                       transaction_index, status, gas_used,
                       cumulative_gas_used, effective_gas_price,
                       contract_address
                FROM evm_transaction_receipts
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block_number,
            )
            _assert_rows_match(
                "evm_transaction_receipts", receipt_rows,
                persisted_receipts, (1,),
            )

            persisted_logs = await connection.fetch(
                """
                SELECT chain_id, tx_hash, log_index, block_number, block_hash,
                       transaction_index, contract_address, topics, data, removed
                FROM evm_logs
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block_number,
            )
            _assert_rows_match(
                "evm_logs", log_rows, persisted_logs, (1, 2),
            )

            persisted_transfers = await connection.fetch(
                """
                SELECT chain_id, tx_hash, log_index, block_number, block_hash,
                       token_address, from_address, to_address, amount_raw
                FROM evm_token_transfers
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block_number,
            )
            _assert_rows_match(
                "evm_token_transfers", transfer_rows,
                persisted_transfers, (1, 2),
            )

            await connection.execute(
                """
                UPDATE evm_blocks
                SET transactions_ingested_at = NOW()
                WHERE chain_id = $1 AND block_number = $2
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
                block_number,
            )

    return BlockTransactionIngestionResult(
        block_number=block_number,
        transaction_count=len(transaction_rows),
        receipt_count=len(receipt_rows),
        log_count=len(log_rows),
        erc20_transfer_count=len(transfer_rows),
        already_ingested=False,
    )

