import os

import pytest

from app.core.config import Settings
from app.db.pool import create_postgres_pool
from app.db.schema import initialize_schema
from app.ingesters.ethereum_rpc import (
    EthereumBlock,
    EthereumLog,
    EthereumTransaction,
    EthereumTransactionReceipt,
)
from app.ingesters.ethereum_transaction_ingester import (
    ingest_ethereum_block_transactions,
)

BASE = 900_000_200
ZERO_HASH = "0x" + "0" * 64
BLOCK_HASH = "0x" + "a" * 64
PARENT_HASH = "0x" + "b" * 64
TX_HASH = "0x" + "c" * 64
CONTRACT = "0x" + "d" * 40
SENDER = "0x" + "1" * 40
RECIPIENT = "0x" + "2" * 40

TRANSFER_TOPIC = (
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
)
FROM_TOPIC = "0x" + "0" * 24 + "1" * 40
TO_TOPIC = "0x" + "0" * 24 + "2" * 40


class FakeClient:
    def __init__(self):
        self.block = EthereumBlock(
            number=BASE,
            block_hash=BLOCK_HASH,
            parent_hash=PARENT_HASH,
            transactions=(
                EthereumTransaction(
                    tx_hash=TX_HASH,
                    block_number=BASE,
                    block_hash=BLOCK_HASH,
                    transaction_index=0,
                    from_address=SENDER,
                    to_address=CONTRACT,
                    nonce=1,
                    gas_limit=100_000,
                    value_raw=0,
                    input_data="0x",
                ),
            ),
        )
        self.receipt = EthereumTransactionReceipt(
            tx_hash=TX_HASH,
            block_number=BASE,
            block_hash=BLOCK_HASH,
            transaction_index=0,
            status=1,
            gas_used=50_000,
            cumulative_gas_used=50_000,
            effective_gas_price=2_000_000_000,
            contract_address=None,
            logs=(
                EthereumLog(
                    block_number=BASE,
                    block_hash=BLOCK_HASH,
                    tx_hash=TX_HASH,
                    transaction_index=0,
                    log_index=0,
                    contract_address=CONTRACT,
                    topics=(TRANSFER_TOPIC, FROM_TOPIC, TO_TOPIC),
                    data="0x" + format(1250, "064x"),
                    removed=False,
                ),
            ),
        )

    def get_block_with_transactions(self, number):
        assert number == BASE
        return self.block

    def get_transaction_receipt(self, tx_hash, verify_mainnet=True):
        assert tx_hash == TX_HASH
        assert verify_mainnet is False
        return self.receipt


@pytest.fixture
async def postgres_pool():
    database_name = os.getenv("CHAINSHIELD_INTEGRATION_DB")
    if database_name != "chainshield_test":
        pytest.skip(
            "Set CHAINSHIELD_INTEGRATION_DB=chainshield_test to run PostgreSQL tests."
        )

    pool = await create_postgres_pool(Settings(postgres_db=database_name))
    try:
        await initialize_schema(pool)

        existing = await pool.fetchval(
            "SELECT COUNT(*) FROM evm_blocks WHERE chain_id = 1"
        )
        if existing:
            pytest.fail(
                f"Refusing to run integration test: chainshield_test contains "
                f"{existing} Ethereum block rows."
            )

        yield pool
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_persists_transaction_data_and_cascades_on_block_deletion(postgres_pool):
    client = FakeClient()

    try:
        await postgres_pool.execute(
            """
            INSERT INTO evm_blocks (chain_id, block_number, block_hash, parent_hash)
            VALUES (1, $1, $2, $3)
            """,
            BASE,
            BLOCK_HASH,
            PARENT_HASH,
        )

        result = await ingest_ethereum_block_transactions(
            postgres_pool,
            client,
            BASE,
        )

        assert result.transaction_count == 1
        assert result.receipt_count == 1
        assert result.log_count == 1
        assert result.erc20_transfer_count == 1
        assert result.already_ingested is False

        transfer = await postgres_pool.fetchrow(
            """
            SELECT token_address, from_address, to_address, amount_raw
            FROM evm_token_transfers
            WHERE chain_id = 1 AND tx_hash = $1 AND log_index = 0
            """,
            TX_HASH,
        )

        assert transfer is not None
        assert transfer["token_address"] == CONTRACT
        assert transfer["from_address"] == SENDER
        assert transfer["to_address"] == RECIPIENT
        assert int(transfer["amount_raw"]) == 1250

        repeated = await ingest_ethereum_block_transactions(
            postgres_pool,
            client,
            BASE,
        )
        assert repeated.already_ingested is True

        for table in (
            "evm_transactions",
            "evm_transaction_receipts",
            "evm_logs",
            "evm_token_transfers",
        ):
            count = await postgres_pool.fetchval(
                f"SELECT COUNT(*) FROM {table} WHERE chain_id = 1 AND block_number = $1",
                BASE,
            )
            assert count == 1, f"Unexpected row count in {table}: {count}"

        await postgres_pool.execute(
            "DELETE FROM evm_blocks WHERE chain_id = 1 AND block_number = $1",
            BASE,
        )

        for table in (
            "evm_transactions",
            "evm_transaction_receipts",
            "evm_logs",
            "evm_token_transfers",
        ):
            count = await postgres_pool.fetchval(
                f"SELECT COUNT(*) FROM {table} WHERE chain_id = 1 AND block_number = $1",
                BASE,
            )
            assert count == 0, f"Orphaned rows remain in {table}: {count}"

    finally:
        await postgres_pool.execute(
            "DELETE FROM evm_blocks WHERE chain_id = 1 AND block_number = $1",
            BASE,
        )
