from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

TEST_ADDRESS = "0x1111111111111111111111111111111111111111"

STATUS_ROW = {
    "first_block_number": 100,
    "latest_block_number": 101,
    "latest_block_hash": "0x" + "a" * 64,
    "total_blocks": 2,
    "processed_blocks": 1,
    "pending_transaction_blocks": 1,
    "total_transactions": 3,
    "total_receipts": 3,
    "total_logs": 4,
    "total_token_transfers": 2,
}

TRANSACTION_ROW = {
    "tx_hash": "0x" + "b" * 64,
    "block_number": 101,
    "block_hash": "0x" + "a" * 64,
    "transaction_index": 0,
    "from_address": TEST_ADDRESS,
    "to_address": "0x2222222222222222222222222222222222222222",
    "nonce": "7",
    "gas_limit": "21000",
    "value_raw": "1000000000000000000",
    "input_data": "0x",
    "observed_at": datetime(2026, 12, 31, tzinfo=UTC),
    "receipt_status": 1,
    "gas_used": "21000",
    "token_transfer_count": 0,
}


class FakeConnection:
    def __init__(self):
        self.fetchrow_calls = []
        self.fetchval_calls = []
        self.fetch_calls = []

    async def fetchrow(self, query, *args):
        self.fetchrow_calls.append((query, args))
        return STATUS_ROW

    async def fetchval(self, query, *args):
        self.fetchval_calls.append((query, args))
        return 3

    async def fetch(self, query, *args):
        self.fetch_calls.append((query, args))
        return [TRANSACTION_ROW]


class FakePool:
    def __init__(self):
        self.connection = FakeConnection()

    @asynccontextmanager
    async def acquire(self):
        yield self.connection


def make_client(*, enabled=False):
    pool = FakePool()
    settings = Settings(
        _env_file=None,
        app_env="test",
        ethereum_ingestion_enabled=enabled,
    )
    return TestClient(create_app(settings, db_pool=pool)), pool


def test_ingestion_status_returns_database_counts_and_configuration():
    client, pool = make_client(enabled=True)

    with client:
        response = client.get("/v1/ethereum/ingestion/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["network"] == "ETHEREUM_MAINNET"
    assert payload["chain_id"] == 1
    assert payload["enabled"] is True
    assert payload["first_block_number"] == 100
    assert payload["latest_block_number"] == 101
    assert payload["total_blocks"] == 2
    assert payload["processed_blocks"] == 1
    assert payload["pending_transaction_blocks"] == 1
    assert payload["total_transactions"] == 3
    assert payload["total_receipts"] == 3
    assert payload["total_logs"] == 4
    assert payload["total_token_transfers"] == 2
    assert len(pool.connection.fetchrow_calls) == 1


def test_transaction_list_returns_paginated_items_and_string_amounts():
    client, pool = make_client()

    with client:
        response = client.get(
            "/v1/ethereum/transactions",
            params={"limit": 1, "offset": 1, "address": TEST_ADDRESS.upper().replace("0X", "0x")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert payload["limit"] == 1
    assert payload["offset"] == 1
    assert len(payload["items"]) == 1
    assert payload["items"][0]["tx_hash"] == TRANSACTION_ROW["tx_hash"]
    assert payload["items"][0]["value_raw"] == "1000000000000000000"
    assert payload["items"][0]["receipt_status"] == 1

    count_args = pool.connection.fetchval_calls[0][1]
    fetch_args = pool.connection.fetch_calls[0][1]
    assert count_args == (1, TEST_ADDRESS.lower())
    assert fetch_args == (1, TEST_ADDRESS.lower(), 1, 1)


def test_transaction_list_rejects_invalid_address_without_querying_database():
    client, pool = make_client()

    with client:
        response = client.get(
            "/v1/ethereum/transactions",
            params={"address": "not-an-address"},
        )

    assert response.status_code == 422
    assert pool.connection.fetchval_calls == []
    assert pool.connection.fetch_calls == []


def test_transaction_list_rejects_out_of_range_page_size():
    client, pool = make_client()

    with client:
        response = client.get(
            "/v1/ethereum/transactions",
            params={"limit": 101},
        )

    assert response.status_code == 422
    assert pool.connection.fetchval_calls == []
