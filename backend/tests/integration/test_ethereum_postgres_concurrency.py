import asyncio
import os
import threading

import pytest

from app.core.config import Settings
from app.db.pool import create_postgres_pool
from app.db.schema import initialize_schema
from app.ingesters.ethereum_block_ingester import (
    BlockIngestionResult,
    EthereumReorgDetected,
    EthereumReorgRecoveryError,
    ingest_ethereum_block,
    recover_ethereum_reorg,
)
from app.ingesters.ethereum_rpc import EthereumBlock

TEST_DATABASE_NAME = "chainshield_test"
LOCK_ID = 8_214_001

BASE_CONCURRENCY = 900_000_000
BASE_RECOVERY = 900_000_100

ZERO_HASH = "0x" + "0" * 64
HASH_A = "0x" + "a" * 64
HASH_B = "0x" + "b" * 64
HASH_C = "0x" + "c" * 64
HASH_D = "0x" + "d" * 64
HASH_E = "0x" + "e" * 64


class StaticClient:
    def __init__(self, block: EthereumBlock):
        self.block = block

    def get_block(self, number: int) -> EthereumBlock:
        if number != self.block.number:
            raise AssertionError(f"Unexpected RPC block request: {number}")
        return self.block


class PausingClient:
    def __init__(self):
        self.replacement_started = threading.Event()
        self.release_replacement = threading.Event()
        self.lock = threading.Lock()
        self.latest_calls = 0

    def get_block(self, number: int) -> EthereumBlock:
        if number == BASE_RECOVERY:
            return EthereumBlock(BASE_RECOVERY, HASH_A, ZERO_HASH)

        if number == BASE_RECOVERY + 1:
            with self.lock:
                self.latest_calls += 1
                call_number = self.latest_calls

            if call_number == 1:
                return EthereumBlock(BASE_RECOVERY + 1, HASH_C, HASH_A)

            self.replacement_started.set()
            if not self.release_replacement.wait(timeout=15):
                raise TimeoutError("Timed out waiting to resume replacement fetch")

            return EthereumBlock(BASE_RECOVERY + 1, HASH_D, HASH_A)

        raise AssertionError(f"Unexpected RPC block request: {number}")


@pytest.fixture
async def postgres_pool():
    database_name = os.getenv("CHAINSHIELD_INTEGRATION_DB")
    if database_name != TEST_DATABASE_NAME:
        pytest.skip(
            f"Set CHAINSHIELD_INTEGRATION_DB={TEST_DATABASE_NAME} to run PostgreSQL tests."
        )

    pool = await create_postgres_pool(Settings(postgres_db=database_name))

    try:
        await initialize_schema(pool)

        existing = await pool.fetchval(
            "SELECT COUNT(*) FROM evm_blocks WHERE chain_id = 1"
        )
        if existing:
            pytest.fail(
                f"Refusing to run integration tests: {TEST_DATABASE_NAME} "
                f"already contains {existing} Ethereum block rows."
            )

        yield pool
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_postgres_advisory_lock_serializes_concurrent_ingestion(postgres_pool):
    block_number = BASE_CONCURRENCY
    client_a = StaticClient(EthereumBlock(block_number, HASH_A, ZERO_HASH))
    client_b = StaticClient(EthereumBlock(block_number, HASH_B, ZERO_HASH))

    try:
        results = await asyncio.gather(
            ingest_ethereum_block(postgres_pool, client_a, block_number),
            ingest_ethereum_block(postgres_pool, client_b, block_number),
            return_exceptions=True,
        )

        successes = [
            result
            for result in results
            if isinstance(result, BlockIngestionResult) and result.inserted
        ]
        conflicts = [
            result for result in results if isinstance(result, EthereumReorgDetected)
        ]

        assert len(successes) == 1
        assert len(conflicts) == 1

        stored_hash = await postgres_pool.fetchval(
            """
            SELECT block_hash FROM evm_blocks
            WHERE chain_id = 1 AND block_number = $1
            """,
            block_number,
        )
        row_count = await postgres_pool.fetchval(
            """
            SELECT COUNT(*) FROM evm_blocks
            WHERE chain_id = 1 AND block_number = $1
            """,
            block_number,
        )

        assert stored_hash in {HASH_A, HASH_B}
        assert row_count == 1
    finally:
        await postgres_pool.execute(
            """
            DELETE FROM evm_blocks
            WHERE chain_id = 1 AND block_number = $1
            """,
            block_number,
        )


@pytest.mark.asyncio
async def test_reorg_recovery_rejects_concurrent_database_change(postgres_pool):
    base = BASE_RECOVERY
    client = PausingClient()
    recovery_task = None
    test_rows_inserted = False

    try:
        await postgres_pool.execute(
            """
            INSERT INTO evm_blocks (chain_id, block_number, block_hash, parent_hash)
            VALUES
                (1, $1, $2, $3),
                (1, $4, $5, $2)
            """,
            base,
            HASH_A,
            ZERO_HASH,
            base + 1,
            HASH_B,
        )
        test_rows_inserted = True

        recovery_task = asyncio.create_task(
            recover_ethereum_reorg(postgres_pool, client, base + 1, 5)
        )

        started = await asyncio.to_thread(
            client.replacement_started.wait,
            12,
        )
        assert started, "Recovery did not reach the replacement-block fetch."

        async with postgres_pool.acquire() as connection:
            async with connection.transaction():
                await connection.execute(
                    "SELECT pg_advisory_xact_lock($1)",
                    LOCK_ID,
                )
                await connection.execute(
                    """
                    UPDATE evm_blocks
                    SET block_hash = $1
                    WHERE chain_id = 1 AND block_number = $2
                    """,
                    HASH_E,
                    base + 1,
                )

        client.release_replacement.set()

        with pytest.raises(
            EthereumReorgRecoveryError,
            match="Stored chain changed during recovery",
        ):
            await recovery_task

        stored_hash = await postgres_pool.fetchval(
            """
            SELECT block_hash FROM evm_blocks
            WHERE chain_id = 1 AND block_number = $1
            """,
            base + 1,
        )
        row_count = await postgres_pool.fetchval(
            """
            SELECT COUNT(*) FROM evm_blocks
            WHERE chain_id = 1 AND block_number BETWEEN $1 AND $2
            """,
            base,
            base + 1,
        )

        assert stored_hash == HASH_E
        assert row_count == 2
    finally:
        client.release_replacement.set()

        if recovery_task is not None:
            if not recovery_task.done():
                recovery_task.cancel()
            await asyncio.gather(recovery_task, return_exceptions=True)

        if test_rows_inserted:
            await postgres_pool.execute(
                """
                DELETE FROM evm_blocks
                WHERE chain_id = 1 AND block_number BETWEEN $1 AND $2
                """,
                base,
                base + 1,
            )
