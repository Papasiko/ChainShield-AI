import asyncio

import pytest

from app.ingesters.ethereum_block_ingester import (
    BlockIngestionResult,
    EthereumBlockIngestionError,
    EthereumReorgDetected,
    ingest_ethereum_block,
)
from app.ingesters.ethereum_rpc import EthereumBlock

HASH_A = "0x" + "a" * 64
HASH_B = "0x" + "b" * 64
HASH_C = "0x" + "c" * 64


class FakeClient:
    def __init__(self, block):
        self.block = block

    def get_block(self, number):
        assert self.block.number == number
        return self.block


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeConnection:
    def __init__(self):
        self.blocks = {}

    def transaction(self):
        return FakeTransaction()

    async def execute(self, query, *args):
        if "pg_advisory_xact_lock" in query:
            return "SELECT"

        if "INSERT INTO evm_blocks" in query:
            chain_id, number, block_hash, parent_hash = args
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
