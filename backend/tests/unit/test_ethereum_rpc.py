import json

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
