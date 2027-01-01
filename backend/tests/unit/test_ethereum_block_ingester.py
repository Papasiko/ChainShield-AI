import asyncio

import pytest

from app.ingesters.ethereum_block_ingester import (
    BlockIngestionResult,
    EthereumBlockIngestionError,
    EthereumReorgDetected,
    EthereumReorgRecoveryError,
    ingest_ethereum_block,
    recover_ethereum_reorg,
)
from app.ingesters.ethereum_rpc import EthereumBlock

HASH_A = "0x" + "a" * 64
HASH_B = "0x" + "b" * 64
HASH_C = "0x" + "c" * 64
HASH_D = "0x" + "d" * 64
HASH_E = "0x" + "e" * 64
HASH_F = "0x" + "f" * 64


class FakeClient:
    def __init__(self, block=None, blocks=None):
        self.block = block
        self.blocks = blocks or {}

    def get_block(self, number):
        if self.block is not None:
            assert self.block.number == number
            return self.block

        if number not in self.blocks:
            raise AssertionError(f"Unexpected RPC block request: {number}")

        return self.blocks[number]


class FakeTransaction:
    def __init__(self, connection):
        self.connection = connection
        self.snapshot = None

    async def __aenter__(self):
        self.snapshot = self.connection.blocks.copy()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self.connection.blocks = self.snapshot
        return False


class FakeConnection:
    def __init__(self):
        self.blocks = {}
        self.fail_on_insert_number = None

    def transaction(self):
        return FakeTransaction(self)

    async def execute(self, query, *args):
        if "pg_advisory_xact_lock" in query:
            return "SELECT"

        if "DELETE FROM evm_blocks" in query:
            chain_id, ancestor = args
            self.blocks = {
                number: block
                for number, block in self.blocks.items()
                if number <= ancestor
            }
            return "DELETE"

        if "INSERT INTO evm_blocks" in query:
            chain_id, number, block_hash, parent_hash = args

            if number == self.fail_on_insert_number:
                raise RuntimeError("Simulated database insert failure")

            self.blocks[number] = {
                "block_hash": block_hash,
                "parent_hash": parent_hash,
            }
            return "INSERT 0 1"

        raise AssertionError(f"Unexpected execute query: {query}")

    async def fetchrow(self, query, *args):
        if "ORDER BY block_number DESC" in query:
            if not self.blocks:
                return None

            number = max(self.blocks)
            return {
                "block_number": number,
                "block_hash": self.blocks[number]["block_hash"],
            }

        if "WHERE chain_id = $1 AND block_number = $2" in query:
            return self.blocks.get(args[1])

        raise AssertionError(f"Unexpected fetch query: {query}")

    async def fetchval(self, query, *args):
        if "MIN(block_number)" in query:
            return min(self.blocks) if self.blocks else None

        raise AssertionError(f"Unexpected fetchval query: {query}")


class FakeAcquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, *args):
        return False


class FakePool:
    def __init__(self):
        self.connection = FakeConnection()

    def acquire(self):
        return FakeAcquire(self.connection)


def make_block(number, block_hash, parent_hash):
    return EthereumBlock(
        number=number,
        block_hash=block_hash,
        parent_hash=parent_hash,
    )


def seed_old_chain(pool):
    pool.connection.blocks = {
        100: {"block_hash": HASH_A, "parent_hash": HASH_C},
        101: {"block_hash": HASH_B, "parent_hash": HASH_A},
        102: {"block_hash": HASH_C, "parent_hash": HASH_B},
    }


def make_replacement_chain():
    return {
        100: make_block(100, HASH_A, HASH_C),
        101: make_block(101, HASH_D, HASH_A),
        102: make_block(102, HASH_E, HASH_D),
        103: make_block(103, HASH_F, HASH_E),
    }


def test_ingests_first_block():
    pool = FakePool()
    block = make_block(100, HASH_A, HASH_C)

    result = asyncio.run(
        ingest_ethereum_block(pool, FakeClient(block), 100)
    )

    assert isinstance(result, BlockIngestionResult)
    assert result.inserted is True
    assert pool.connection.blocks[100]["block_hash"] == HASH_A


def test_same_block_is_idempotent():
    pool = FakePool()
    block = make_block(100, HASH_A, HASH_C)

    first = asyncio.run(
        ingest_ethereum_block(pool, FakeClient(block), 100)
    )
    second = asyncio.run(
        ingest_ethereum_block(pool, FakeClient(block), 100)
    )

    assert first.inserted is True
    assert second.inserted is False
    assert len(pool.connection.blocks) == 1


def test_ingests_next_block_with_matching_parent():
    pool = FakePool()
    first = make_block(100, HASH_A, HASH_C)
    second = make_block(101, HASH_B, HASH_A)

    asyncio.run(ingest_ethereum_block(pool, FakeClient(first), 100))
    result = asyncio.run(
        ingest_ethereum_block(pool, FakeClient(second), 101)
    )

    assert result.inserted is True
    assert len(pool.connection.blocks) == 2


def test_rejects_block_with_wrong_parent_hash():
    pool = FakePool()
    first = make_block(100, HASH_A, HASH_C)
    second = make_block(101, HASH_B, HASH_C)

    asyncio.run(ingest_ethereum_block(pool, FakeClient(first), 100))

    with pytest.raises(EthereumReorgDetected):
        asyncio.run(
            ingest_ethereum_block(pool, FakeClient(second), 101)
        )

    assert len(pool.connection.blocks) == 1


def test_rejects_block_gap():
    pool = FakePool()
    first = make_block(100, HASH_A, HASH_C)
    later = make_block(102, HASH_B, HASH_A)

    asyncio.run(ingest_ethereum_block(pool, FakeClient(first), 100))

    with pytest.raises(EthereumBlockIngestionError):
        asyncio.run(
            ingest_ethereum_block(pool, FakeClient(later), 102)
        )

    assert len(pool.connection.blocks) == 1


def test_rejects_different_hash_for_stored_block():
    pool = FakePool()
    original = make_block(100, HASH_A, HASH_C)
    conflicting = make_block(100, HASH_B, HASH_C)

    asyncio.run(
        ingest_ethereum_block(pool, FakeClient(original), 100)
    )

    with pytest.raises(EthereumReorgDetected):
        asyncio.run(
            ingest_ethereum_block(pool, FakeClient(conflicting), 100)
        )

    assert pool.connection.blocks[100]["block_hash"] == HASH_A


def test_recovers_reorganization_and_replaces_stored_suffix():
    pool = FakePool()
    seed_old_chain(pool)

    result = asyncio.run(
        recover_ethereum_reorg(
            pool,
            FakeClient(blocks=make_replacement_chain()),
            target_block_number=103,
            max_reorg_depth=64,
        )
    )

    assert result.common_ancestor == 100
    assert result.removed_blocks == 2
    assert result.inserted_blocks == 3
    assert pool.connection.blocks[101]["block_hash"] == HASH_D
    assert pool.connection.blocks[102]["block_hash"] == HASH_E
    assert pool.connection.blocks[103]["block_hash"] == HASH_F


def test_rejects_reorganization_beyond_maximum_depth():
    pool = FakePool()
    seed_old_chain(pool)

    remote_blocks = make_replacement_chain()

    with pytest.raises(EthereumReorgRecoveryError):
        asyncio.run(
            recover_ethereum_reorg(
                pool,
                FakeClient(blocks=remote_blocks),
                target_block_number=103,
                max_reorg_depth=1,
            )
        )

    assert pool.connection.blocks[101]["block_hash"] == HASH_B
    assert pool.connection.blocks[102]["block_hash"] == HASH_C


def test_rejects_inconsistent_replacement_chain_without_mutation():
    pool = FakePool()
    seed_old_chain(pool)

    remote_blocks = make_replacement_chain()
    remote_blocks[101] = make_block(101, HASH_D, HASH_C)

    with pytest.raises(EthereumReorgRecoveryError):
        asyncio.run(
            recover_ethereum_reorg(
                pool,
                FakeClient(blocks=remote_blocks),
                target_block_number=103,
                max_reorg_depth=64,
            )
        )

    assert pool.connection.blocks[101]["block_hash"] == HASH_B
    assert pool.connection.blocks[102]["block_hash"] == HASH_C


def test_rolls_back_recovery_when_replacement_insert_fails():
    pool = FakePool()
    seed_old_chain(pool)
    pool.connection.fail_on_insert_number = 102

    with pytest.raises(RuntimeError, match="Simulated database insert failure"):
        asyncio.run(
            recover_ethereum_reorg(
                pool,
                FakeClient(blocks=make_replacement_chain()),
                target_block_number=103,
                max_reorg_depth=64,
            )
        )

    assert pool.connection.blocks[101]["block_hash"] == HASH_B
    assert pool.connection.blocks[102]["block_hash"] == HASH_C
    assert 103 not in pool.connection.blocks

def make_long_chain(start, end):
    blocks = {}
    previous_hash = "0x" + "0" * 64

    for number in range(start, end + 1):
        block_hash = "0x" + f"{number:064x}"
        blocks[number] = {
            "block_hash": block_hash,
            "parent_hash": previous_hash,
        }
        previous_hash = block_hash

    return blocks


def make_fork_chain(old_chain, ancestor, target):
    blocks = {
        ancestor: make_block(
            ancestor,
            old_chain[ancestor]["block_hash"],
            old_chain[ancestor]["parent_hash"],
        )
    }

    previous_hash = old_chain[ancestor]["block_hash"]

    for number in range(ancestor + 1, target + 1):
        block_hash = "0x" + f"{number + 10000:064x}"
        blocks[number] = make_block(number, block_hash, previous_hash)
        previous_hash = block_hash

    return blocks


def test_recovers_reorganization_at_exact_maximum_depth():
    pool = FakePool()
    pool.connection.blocks = make_long_chain(100, 200)

    remote_blocks = make_fork_chain(
        pool.connection.blocks,
        ancestor=136,
        target=201,
    )

    result = asyncio.run(
        recover_ethereum_reorg(
            pool,
            FakeClient(blocks=remote_blocks),
            target_block_number=201,
            max_reorg_depth=64,
        )
    )

    assert result.common_ancestor == 136
    assert result.removed_blocks == 64
    assert result.inserted_blocks == 65
    assert pool.connection.blocks[201]["block_hash"] == remote_blocks[201].block_hash


def test_rejects_reorganization_one_block_beyond_maximum_depth():
    pool = FakePool()
    pool.connection.blocks = make_long_chain(100, 200)
    original_blocks = pool.connection.blocks.copy()

    remote_blocks = make_fork_chain(
        original_blocks,
        ancestor=135,
        target=201,
    )

    with pytest.raises(EthereumReorgRecoveryError):
        asyncio.run(
            recover_ethereum_reorg(
                pool,
                FakeClient(blocks=remote_blocks),
                target_block_number=201,
                max_reorg_depth=64,
            )
        )

    assert pool.connection.blocks == original_blocks
