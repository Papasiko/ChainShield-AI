import json
from urllib.error import HTTPError

import pytest

from app.ingesters import ethereum_rpc


class FakeResponse:
    def __init__(self, result):
        self.result = result

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": self.result}).encode()


def test_get_block_returns_validated_block(monkeypatch):
    block_hash = "0x" + "a" * 64
    parent_hash = "0x" + "b" * 64
    responses = [
        FakeResponse("0x1"),
        FakeResponse({
            "number": "0x10",
            "hash": block_hash,
            "parentHash": parent_hash,
        }),
    ]
    captured = []

    def fake_urlopen(request, timeout):
        captured.append((json.loads(request.data.decode()), timeout))
        return responses.pop(0)

    monkeypatch.setattr(ethereum_rpc, "urlopen", fake_urlopen)

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid", 5.0)
    block = client.get_block(16)

    assert block == ethereum_rpc.EthereumBlock(
        number=16,
        block_hash=block_hash,
        parent_hash=parent_hash,
    )
    assert captured[0][0]["method"] == "eth_chainId"
    assert captured[1][0]["method"] == "eth_getBlockByNumber"
    assert captured[1][0]["params"] == ["0x10", False]
    assert all(timeout == 5.0 for _, timeout in captured)


def test_get_block_rejects_non_mainnet(monkeypatch):
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse("0x89"),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="not Ethereum Mainnet"):
        client.get_block(16)


@pytest.mark.parametrize("block_number", [-1, 2**63, True, 1.5, "10"])
def test_get_block_rejects_invalid_block_number(block_number):
    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ValueError):
        client.get_block(block_number)


def test_get_block_rejects_null_block(monkeypatch):
    responses = [FakeResponse("0x1"), FakeResponse(None)]
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: responses.pop(0),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="no block"):
        client.get_block(16)


def test_get_block_rejects_invalid_hash(monkeypatch):
    responses = [
        FakeResponse("0x1"),
        FakeResponse({
            "number": "0x10",
            "hash": "invalid",
            "parentHash": "0x" + "b" * 64,
        }),
    ]
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: responses.pop(0),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="invalid block hash"):
        client.get_block(16)


def test_get_block_rejects_mismatched_number(monkeypatch):
    responses = [
        FakeResponse("0x1"),
        FakeResponse({
            "number": "0x11",
            "hash": "0x" + "a" * 64,
            "parentHash": "0x" + "b" * 64,
        }),
    ]
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: responses.pop(0),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="different block number"):
        client.get_block(16)

def test_get_block_number_returns_validated_mainnet_height(monkeypatch):
    responses = [
        FakeResponse("0x1"),
        FakeResponse("0x198"),
    ]
    captured = []

    def fake_urlopen(request, timeout):
        captured.append(json.loads(request.data.decode()))
        return responses.pop(0)

    monkeypatch.setattr(ethereum_rpc, "urlopen", fake_urlopen)

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")
    assert client.get_block_number() == 408

    assert captured[0]["method"] == "eth_chainId"
    assert captured[1]["method"] == "eth_blockNumber"
    assert captured[1]["params"] == []


def test_get_block_number_rejects_non_mainnet(monkeypatch):
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse("0x89"),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="not Ethereum Mainnet"):
        client.get_block_number()


@pytest.mark.parametrize("result", [None, 123, "invalid", "0x"])
def test_get_block_number_rejects_invalid_response(monkeypatch, result):
    responses = [FakeResponse("0x1"), FakeResponse(result)]
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: responses.pop(0),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="invalid latest block number"):
        client.get_block_number()


def test_get_block_number_rejects_out_of_range_value(monkeypatch):
    responses = [FakeResponse("0x1"), FakeResponse(hex(2**63))]
    monkeypatch.setattr(
        ethereum_rpc,
        "urlopen",
        lambda *_args, **_kwargs: responses.pop(0),
    )

    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid")

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="out-of-range"):
        client.get_block_number()
def test_rpc_call_retries_transient_connection_errors(monkeypatch):
    calls = []
    delays = []

    def fake_urlopen(_request, timeout):
        calls.append(timeout)
        if len(calls) < 3:
            raise OSError("connection reset")
        return FakeResponse("0x1")

    monkeypatch.setattr(ethereum_rpc, "urlopen", fake_urlopen)
    monkeypatch.setattr(
        ethereum_rpc.time,
        "sleep",
        lambda delay: delays.append(delay),
    )

    client = ethereum_rpc.EthereumRpcClient(
        "https://rpc.example.invalid",
        5.0,
    )

    assert client._call("eth_chainId", []) == "0x1"
    assert len(calls) == 3
    assert delays == [0.25, 0.5]


def test_rpc_call_retries_transient_http_503(monkeypatch):
    calls = []
    delays = []

    def fake_urlopen(_request, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise HTTPError(
                "https://rpc.example.invalid",
                503,
                "Service Unavailable",
                None,
                None,
            )
        return FakeResponse("0x1")

    monkeypatch.setattr(ethereum_rpc, "urlopen", fake_urlopen)
    monkeypatch.setattr(
        ethereum_rpc.time,
        "sleep",
        lambda delay: delays.append(delay),
    )

    client = ethereum_rpc.EthereumRpcClient(
        "https://rpc.example.invalid",
        5.0,
    )

    assert client._call("eth_chainId", []) == "0x1"
    assert len(calls) == 2
    assert delays == [0.25]


def test_rpc_call_does_not_retry_http_403(monkeypatch):
    calls = []
    delays = []

    def fake_urlopen(_request, timeout):
        calls.append(1)
        raise HTTPError(
            "https://rpc.example.invalid",
            403,
            "Forbidden",
            None,
            None,
        )

    monkeypatch.setattr(ethereum_rpc, "urlopen", fake_urlopen)
    monkeypatch.setattr(
        ethereum_rpc.time,
        "sleep",
        lambda delay: delays.append(delay),
    )

    client = ethereum_rpc.EthereumRpcClient(
        "https://rpc.example.invalid",
        5.0,
    )

    with pytest.raises(
        ethereum_rpc.EthereumRpcError,
        match="request failed",
    ):
        client._call("eth_chainId", [])

    assert len(calls) == 1
    assert delays == []
