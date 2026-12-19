import json
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from app.api import ethereum
from app.core.config import Settings
from app.main import create_app

TEST_ADDRESS = "0x1111111111111111111111111111111111111111"


class FakeConnection:
    def __init__(self):
        self.executed = []

    async def execute(self, query, *args):
        self.executed.append((query, args))
        return "INSERT 0 1"


class FakePool:
    def __init__(self):
        self.connection = FakeConnection()

    @asynccontextmanager
    async def acquire(self):
        yield self.connection


def make_client():
    pool = FakePool()
    settings = Settings(
        _env_file=None,
        app_env="test",
        ethereum_rpc_url="https://rpc.example.invalid",
    )
    return TestClient(create_app(settings, db_pool=pool)), pool


def test_validates_evm_address_and_rejects_invalid_values():
    assert ethereum.EthereumFreezeRequest(address=TEST_ADDRESS).address == TEST_ADDRESS
    for address in ("not-an-address", "0x1234", "0x" + "g" * 40):
        with pytest.raises(ValueError):
            ethereum.EthereumFreezeRequest(address=address)


def test_ethereum_blacklist_check_records_audit(monkeypatch):
    async def fake_query(_request, _address):
        return True, 21_000_000

    monkeypatch.setattr(ethereum, "query_ethereum_usdt_blacklist", fake_query)
    client, pool = make_client()
    with client:
        response = client.post("/v1/screening/ethereum-usdt-freeze", json={"address": TEST_ADDRESS})

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "BLACKLISTED"
    assert payload["network"] == "ETHEREUM_MAINNET"
    assert payload["asset"] == "USDT"
    assert payload["block_number"] == 21_000_000
    assert payload["check_type"] == "LIVE_READ_ONLY_CONTRACT_QUERY"
    assert len(pool.connection.executed) == 1
    args = pool.connection.executed[0][1]
    assert args[1] == TEST_ADDRESS
    assert args[2] == "BLACKLISTED"
    assert args[4] == 21_000_000
    assert args[5] == ethereum.ETHEREUM_USDT_CONTRACT


def test_ethereum_rpc_failure_is_not_reported_as_clear(monkeypatch):
    async def failed_query(_request, _address):
        raise RuntimeError("Ethereum RPC request failed: eth_call")

    monkeypatch.setattr(ethereum, "query_ethereum_usdt_blacklist", failed_query)
    client, pool = make_client()
    with client:
        response = client.post("/v1/screening/ethereum-usdt-freeze", json={"address": TEST_ADDRESS})
    assert response.status_code == 503
    assert pool.connection.executed == []


def test_ethereum_rpc_encodes_read_call_and_pins_block(monkeypatch):
    class FakeResponse:
        def __init__(self, result):
            self.result = result

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({"jsonrpc": "2.0", "id": 1, "result": self.result}).encode()

    responses = [
        FakeResponse("0x1"),
        FakeResponse("0x1406f40"),
        FakeResponse("0x" + "0" * 63 + "1"),
    ]
    captured = []

    def fake_urlopen(request, timeout):
        captured.append((json.loads(request.data.decode()), timeout))
        return responses.pop(0)

    monkeypatch.setattr(ethereum, "urlopen", fake_urlopen)
    blacklisted, block_number = ethereum._call_ethereum_usdt_blacklist(
        "https://rpc.example.invalid", TEST_ADDRESS, 5.0
    )

    assert blacklisted is True
    assert block_number == int("1406f40", 16)
    assert captured[0][0]["method"] == "eth_chainId"
    assert captured[1][0]["method"] == "eth_blockNumber"
    assert captured[2][0]["method"] == "eth_call"
    assert captured[2][0]["params"][0]["to"] == ethereum.ETHEREUM_USDT_CONTRACT
    assert captured[2][0]["params"][0]["data"] == (
        ethereum.ETHEREUM_USDT_BLACKLIST_SELECTOR + TEST_ADDRESS[2:].lower().rjust(64, "0")
    )
    assert captured[2][0]["params"][1] == hex(block_number)
    assert all(timeout == 5.0 for _, timeout in captured)


def test_ethereum_rpc_rejects_json_rpc_errors_and_invalid_bool(monkeypatch):
    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps(self.payload).encode()

    monkeypatch.setattr(
        ethereum,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse({"jsonrpc": "2.0", "id": 1, "error": {"code": -32000}}),
    )
    with pytest.raises(RuntimeError, match="RPC returned an error"):
        ethereum._ethereum_rpc_call("https://rpc.example.invalid", "eth_blockNumber", [], 2.0)

    responses = [
        FakeResponse({"result": "0x1"}),
        FakeResponse({"result": "0x10"}),
        FakeResponse({"result": "0x" + "0" * 63 + "2"}),
    ]
    monkeypatch.setattr(ethereum, "urlopen", lambda *_args, **_kwargs: responses.pop(0))
    with pytest.raises(RuntimeError, match="invalid blacklist flag"):
        ethereum._call_ethereum_usdt_blacklist("https://rpc.example.invalid", TEST_ADDRESS, 2.0)


def test_ethereum_rpc_rejects_non_mainnet_chain(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({"jsonrpc": "2.0", "id": 1, "result": "0x89"}).encode()

    monkeypatch.setattr(ethereum, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    with pytest.raises(RuntimeError, match="not connected to Ethereum Mainnet"):
        ethereum._call_ethereum_usdt_blacklist("https://rpc.example.invalid", TEST_ADDRESS, 2.0)
