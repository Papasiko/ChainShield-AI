from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.api import tron
from app.core.config import Settings
from app.main import create_app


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
    settings = Settings(_env_file=None, app_env="test", tron_rpc_url="https://rpc.example.invalid")
    return TestClient(create_app(settings, db_pool=pool)), pool


def test_validates_known_tron_mainnet_address():
    assert tron.TronFreezeRequest(address=tron.TRON_USDT_CONTRACT).address == tron.TRON_USDT_CONTRACT


@pytest.mark.parametrize("address", ["not-a-tron-address", "T111111111111111111111111111111111"])
def test_rejects_invalid_tron_address(address):
    with pytest.raises(ValueError):
        tron.TronFreezeRequest(address=address)


def test_tron_usdt_blacklist_check_records_audit(monkeypatch):
    async def fake_query(_request, _address):
        return True

    monkeypatch.setattr(tron, "query_usdt_blacklist", fake_query)
    client, pool = make_client()
    with client:
        response = client.post("/v1/screening/tron-usdt-freeze", json={"address": tron.TRON_USDT_CONTRACT})

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "BLACKLISTED"
    assert payload["asset"] == "USDT"
    assert payload["check_type"] == "LIVE_READ_ONLY_CONTRACT_QUERY"
    assert len(pool.connection.executed) == 1
    assert pool.connection.executed[0][1][2] == "BLACKLISTED"


def test_tron_rpc_failure_is_not_reported_as_clear(monkeypatch):
    async def failed_query(_request, _address):
        raise RuntimeError("TRON RPC request failed")

    monkeypatch.setattr(tron, "query_usdt_blacklist", failed_query)
    client, pool = make_client()
    with client:
        response = client.post("/v1/screening/tron-usdt-freeze", json={"address": tron.TRON_USDT_CONTRACT})
    assert response.status_code == 503
    assert pool.connection.executed == []


def test_tron_constant_call_uses_official_usdt_contract_and_decodes_boolean(monkeypatch):
    import json

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({
                "result": {"result": True},
                "transaction": {"ret": [{"ret": "SUCCESS"}]},
                "constant_result": ["0" * 63 + "1"],
            }).encode()

    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["body"] = json.loads(request.data.decode())
        captured["headers"] = dict(request.header_items())
        return FakeResponse()

    monkeypatch.setattr(tron, "urlopen", fake_urlopen)
    assert tron._call_tron_constant_contract(
        "https://rpc.example.invalid", "test-key", tron.TRON_USDT_CONTRACT, 4.0
    ) is True
    assert captured["url"].endswith("/wallet/triggerconstantcontract")
    assert captured["timeout"] == 4.0
    assert captured["body"]["contract_address"] == tron.TRON_USDT_CONTRACT
    assert captured["body"]["function_selector"] == "getBlackListStatus(address)"
    assert captured["body"]["parameter"].endswith("a614f803b6fd780986a42c78ec9c7f77e6ded13c")
    assert captured["headers"]["Tron-pro-api-key"] == "test-key"


def test_tron_constant_call_rejects_failed_contract_execution(monkeypatch):
    import json

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({
                "result": {"result": True},
                "transaction": {"ret": [{"ret": "FAILED"}]},
                "constant_result": ["0" * 64],
            }).encode()

    monkeypatch.setattr(tron, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    with pytest.raises(RuntimeError, match="contract read-only call failed"):
        tron._call_tron_constant_contract(
            "https://rpc.example.invalid", None, tron.TRON_USDT_CONTRACT, 4.0
        )
