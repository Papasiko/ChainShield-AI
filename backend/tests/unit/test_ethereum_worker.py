import asyncio

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.ingesters import ethereum_worker
from app.ingesters.ethereum_block_ingester import (
    BlockIngestionResult,
    EthereumReorgDetected,
    EthereumReorgRecoveryError,
    ReorgRecoveryResult,
)
from app.ingesters.ethereum_rpc import EthereumBlock, EthereumRpcError
from app.ingesters.ethereum_transaction_ingester import BlockTransactionIngestionResult


class FakeConnection:
    def __init__(self, latest_block=None, pending_blocks=None):
        self.latest_block = latest_block
        self.pending_blocks = list(pending_blocks or [])

    async def fetchval(self, query, *args):
        assert "MAX(block_number)" in query
        return self.latest_block

    async def fetch(self, query, *args):
        assert "transactions_ingested_at IS NULL" in query
        pending = self.pending_blocks
        self.pending_blocks = []
        return pending


class FakeAcquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, *args):
        return False


class FakePool:
    def __init__(self, latest_block=None, pending_blocks=None):
        self.connection = FakeConnection(latest_block, pending_blocks)

    def acquire(self):
        return FakeAcquire(self.connection)


class FakeClient:
    def __init__(self, rpc_url, timeout):
        self.head = 105
        self.error = None

    def get_block_number(self):
        if self.error is not None:
            raise self.error
        return self.head


def make_result(number):
    block = EthereumBlock(
        number=number,
        block_hash="0x" + format(number, "064x"),
        parent_hash="0x" + format(number - 1, "064x"),
    )
    return BlockIngestionResult(block=block, inserted=True)


def make_settings(**overrides):
    return Settings(
        _env_file=None,
        app_env="test",
        ethereum_ingestion_enabled=True,
        ethereum_ingestion_poll_seconds=0.01,
        **overrides,
    )


def stop_on_wait(monkeypatch):
    async def fake_wait(stop_event, seconds):
        stop_event.set()
        return True

    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)


def test_worker_starts_from_configured_block_and_respects_confirmations(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool()
    processed = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)
    stop_on_wait(monkeypatch)

    async def fake_ingest(pool, client, number):
        processed.append(number)
        return make_result(number)

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(
                ethereum_ingestion_start_block=100,
                ethereum_ingestion_confirmations=2,
            ),
            stop_event,
        )
    )

    assert processed == [100, 101, 102, 103]


def test_worker_resumes_after_latest_stored_block(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(latest_block=102)
    processed = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)
    stop_on_wait(monkeypatch)

    async def fake_ingest(pool, client, number):
        processed.append(number)
        return make_result(number)

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert processed == [103, 104]


def test_worker_waits_when_start_block_is_not_configured(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool()
    processed = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)

    async def fake_ingest(pool, client, number):
        processed.append(number)
        return make_result(number)

    async def fake_wait(event, seconds):
        event.set()
        return True

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)
    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(),
            stop_event,
        )
    )

    assert processed == []


def test_worker_recovers_after_reorganization(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(latest_block=99)
    attempts = []
    recoveries = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)
    stop_on_wait(monkeypatch)

    async def fake_ingest(pool, client, number):
        attempts.append(number)
        raise EthereumReorgDetected("test reorganization")

    async def fake_recover(pool, client, target_block_number, max_reorg_depth):
        recoveries.append((target_block_number, max_reorg_depth))
        return ReorgRecoveryResult(
            common_ancestor=98,
            removed_blocks=1,
            inserted_blocks=6,
        )

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)
    monkeypatch.setattr(ethereum_worker, "recover_ethereum_reorg", fake_recover)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert attempts == [100]
    assert recoveries == [(104, 64)]


def test_worker_stops_when_reorganization_cannot_be_recovered(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(latest_block=99)
    attempts = []
    waits = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)

    async def fake_ingest(pool, client, number):
        attempts.append(number)
        raise EthereumReorgDetected("test reorganization")

    async def fake_recover(*args, **kwargs):
        raise EthereumReorgRecoveryError("no common ancestor")

    async def fake_wait(event, seconds):
        waits.append(seconds)
        return False

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)
    monkeypatch.setattr(ethereum_worker, "recover_ethereum_reorg", fake_recover)
    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert attempts == [100]
    assert waits == []


def test_worker_retries_after_rpc_error(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool()
    waits = []

    class FailingClient(FakeClient):
        def get_block_number(self):
            raise EthereumRpcError("temporary RPC failure")

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FailingClient)

    async def fake_wait(event, seconds):
        waits.append(seconds)
        event.set()
        return True

    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(),
            stop_event,
        )
    )

    assert waits == [0.01]


def test_worker_retries_when_rpc_fails_during_recovery(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(latest_block=99)
    waits = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)

    async def fake_ingest(pool, client, number):
        raise EthereumReorgDetected("test reorganization")

    async def fake_recover(*args, **kwargs):
        raise EthereumRpcError("temporary recovery RPC failure")

    async def fake_wait(event, seconds):
        waits.append(seconds)
        event.set()
        return True

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)
    monkeypatch.setattr(ethereum_worker, "recover_ethereum_reorg", fake_recover)
    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert waits == [0.01]


def test_reorg_depth_defaults_to_64():
    settings = Settings(_env_file=None, app_env="test")

    assert settings.ethereum_ingestion_max_reorg_depth == 64


def test_reorg_depth_must_be_at_least_one():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            ethereum_ingestion_max_reorg_depth=0,
        )


def test_worker_retries_after_unexpected_recovery_error(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(latest_block=99)
    waits = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)

    async def fake_ingest(pool, client, number):
        raise EthereumReorgDetected("test reorganization")

    async def fake_recover(*args, **kwargs):
        raise RuntimeError("simulated database failure")

    async def fake_wait(event, seconds):
        waits.append(seconds)
        event.set()
        return True

    monkeypatch.setattr(ethereum_worker, "ingest_ethereum_block", fake_ingest)
    monkeypatch.setattr(ethereum_worker, "recover_ethereum_reorg", fake_recover)
    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert waits == [0.01]
def test_worker_processes_pending_transaction_blocks_after_restart(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(
        latest_block=104,
        pending_blocks=[
            {"block_number": 103},
            {"block_number": 104},
        ],
    )
    processed = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)
    stop_on_wait(monkeypatch)

    async def fake_ingest_transactions(pool, client, number):
        processed.append(number)
        return BlockTransactionIngestionResult(
            block_number=number,
            transaction_count=1,
            receipt_count=1,
            log_count=2,
            erc20_transfer_count=1,
            already_ingested=False,
        )

    monkeypatch.setattr(
        ethereum_worker,
        "ingest_ethereum_block_transactions",
        fake_ingest_transactions,
    )

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert processed == [103, 104]


def test_worker_stops_before_processing_next_pending_block(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(
        latest_block=104,
        pending_blocks=[
            {"block_number": 103},
            {"block_number": 104},
        ],
    )
    processed = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)
    stop_on_wait(monkeypatch)

    async def fake_ingest_transactions(pool, client, number):
        processed.append(number)

        if number == 103:
            stop_event.set()

        return BlockTransactionIngestionResult(
            block_number=number,
            transaction_count=1,
            receipt_count=1,
            log_count=1,
            erc20_transfer_count=0,
            already_ingested=False,
        )

    monkeypatch.setattr(
        ethereum_worker,
        "ingest_ethereum_block_transactions",
        fake_ingest_transactions,
    )

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert processed == [103]
