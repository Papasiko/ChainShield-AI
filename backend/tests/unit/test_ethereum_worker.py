import asyncio

from app.core.config import Settings
from app.ingesters import ethereum_worker
from app.ingesters.ethereum_block_ingester import (
    BlockIngestionResult,
    EthereumReorgDetected,
)
from app.ingesters.ethereum_rpc import EthereumBlock, EthereumRpcError


class FakeConnection:
    def __init__(self, latest_block=None):
        self.latest_block = latest_block

    async def fetchval(self, query, *args):
        assert "MAX(block_number)" in query
        return self.latest_block


class FakeAcquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, *args):
        return False


class FakePool:
    def __init__(self, latest_block=None):
        self.connection = FakeConnection(latest_block)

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

    monkeypatch.setattr(
        ethereum_worker,
        "ingest_ethereum_block",
        fake_ingest,
    )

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

    monkeypatch.setattr(
        ethereum_worker,
        "ingest_ethereum_block",
        fake_ingest,
    )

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

    monkeypatch.setattr(
        ethereum_worker,
        "ingest_ethereum_block",
        fake_ingest,
    )
    monkeypatch.setattr(ethereum_worker, "_wait_or_stop", fake_wait)

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(),
            stop_event,
        )
    )

    assert processed == []


def test_worker_stops_on_reorganization(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool(latest_block=99)
    attempts = []

    monkeypatch.setattr(ethereum_worker, "EthereumRpcClient", FakeClient)

    async def fake_ingest(pool, client, number):
        attempts.append(number)
        raise EthereumReorgDetected("test reorganization")

    monkeypatch.setattr(
        ethereum_worker,
        "ingest_ethereum_block",
        fake_ingest,
    )

    asyncio.run(
        ethereum_worker.run_ethereum_ingestion_worker(
            pool,
            make_settings(ethereum_ingestion_confirmations=1),
            stop_event,
        )
    )

    assert attempts == [100]


def test_worker_retries_after_rpc_error(monkeypatch):
    stop_event = asyncio.Event()
    pool = FakePool()
    waits = []

    class FailingClient(FakeClient):
        def get_block_number(self):
            raise EthereumRpcError("temporary RPC failure")

    monkeypatch.setattr(
        ethereum_worker,
        "EthereumRpcClient",
        FailingClient,
    )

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
