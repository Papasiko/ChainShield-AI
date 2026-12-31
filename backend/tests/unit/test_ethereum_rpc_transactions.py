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
        return json.dumps(
            {"jsonrpc": "2.0", "id": 1, "result": self.result}
        ).encode()


BLOCK_HASH = "0x" + "a" * 64
PARENT_HASH = "0x" + "b" * 64
TX_HASH = "0x" + "c" * 64
CONTRACT_ADDRESS = "0x" + "d" * 40
FROM_ADDRESS = "0x" + "1" * 40
TO_ADDRESS = "0x" + "2" * 40
TRANSFER_TOPIC = "0xddf252ad" + "0" * 56
FROM_TOPIC = "0x" + "0" * 24 + "1" * 40
TO_TOPIC = "0x" + "0" * 24 + "2" * 40


def make_transaction():
    return {
        "hash": TX_HASH,
        "blockNumber": "0x10",
        "blockHash": BLOCK_HASH,
        "transactionIndex": "0x0",
        "from": FROM_ADDRESS,
        "to": TO_ADDRESS,
        "nonce": "0x1",
        "gas": "0x5208",
        "value": "0xde0b6b3a7640000",
        "input": "0x",
    }


def make_receipt():
    return {
        "transactionHash": TX_HASH,
        "blockNumber": "0x10",
        "blockHash": BLOCK_HASH,
        "transactionIndex": "0x0",
        "status": "0x1",
        "gasUsed": "0x5208",
        "cumulativeGasUsed": "0x5208",
        "effectiveGasPrice": "0x3b9aca00",
        "contractAddress": None,
        "logs": [
            {
                "address": CONTRACT_ADDRESS,
                "topics": [TRANSFER_TOPIC, FROM_TOPIC, TO_TOPIC],
                "data": "0x" + "0" * 63 + "1",
                "blockNumber": "0x10",
                "blockHash": BLOCK_HASH,
                "transactionHash": TX_HASH,
                "transactionIndex": "0x0",
                "logIndex": "0x3",
                "removed": False,
            }
        ],
    }


def make_client(monkeypatch, results):
    responses = [FakeResponse(result) for result in results]
    captured = []

    def fake_urlopen(request, timeout):
        captured.append((json.loads(request.data.decode()), timeout))
        return responses.pop(0)

    monkeypatch.setattr(ethereum_rpc, "urlopen", fake_urlopen)
    client = ethereum_rpc.EthereumRpcClient("https://rpc.example.invalid", 5.0)
    return client, captured


def test_get_block_with_transactions_returns_validated_transactions(monkeypatch):
    block = {
        "number": "0x10",
        "hash": BLOCK_HASH,
        "parentHash": PARENT_HASH,
        "transactions": [make_transaction()],
    }
    client, captured = make_client(monkeypatch, ["0x1", block])

    result = client.get_block_with_transactions(16)

    assert result.number == 16
    assert result.block_hash == BLOCK_HASH
    assert len(result.transactions) == 1

    transaction = result.transactions[0]
    assert transaction.tx_hash == TX_HASH
    assert transaction.block_number == 16
    assert transaction.transaction_index == 0
    assert transaction.from_address == FROM_ADDRESS
    assert transaction.to_address == TO_ADDRESS
    assert transaction.nonce == 1
    assert transaction.gas_limit == 21000
    assert transaction.value_raw == 10**18
    assert transaction.input_data == "0x"

    assert captured[0][0]["method"] == "eth_chainId"
    assert captured[1][0]["method"] == "eth_getBlockByNumber"
    assert captured[1][0]["params"] == ["0x10", True]
    assert all(timeout == 5.0 for _, timeout in captured)


def test_get_block_with_transactions_rejects_transaction_from_another_block(
    monkeypatch,
):
    transaction = make_transaction()
    transaction["blockHash"] = PARENT_HASH
    block = {
        "number": "0x10",
        "hash": BLOCK_HASH,
        "parentHash": PARENT_HASH,
        "transactions": [transaction],
    }
    client, _ = make_client(monkeypatch, ["0x1", block])

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="does not belong"):
        client.get_block_with_transactions(16)


def test_get_transaction_receipt_returns_validated_logs(monkeypatch):
    client, captured = make_client(monkeypatch, ["0x1", make_receipt()])

    receipt = client.get_transaction_receipt(TX_HASH)

    assert receipt.tx_hash == TX_HASH
    assert receipt.block_number == 16
    assert receipt.block_hash == BLOCK_HASH
    assert receipt.transaction_index == 0
    assert receipt.status == 1
    assert receipt.gas_used == 21000
    assert receipt.cumulative_gas_used == 21000
    assert receipt.effective_gas_price == 1_000_000_000
    assert receipt.contract_address is None
    assert len(receipt.logs) == 1

    log = receipt.logs[0]
    assert log.contract_address == CONTRACT_ADDRESS
    assert log.topics == (TRANSFER_TOPIC, FROM_TOPIC, TO_TOPIC)
    assert log.log_index == 3
    assert log.data == "0x" + "0" * 63 + "1"
    assert log.removed is False

    assert captured[0][0]["method"] == "eth_chainId"
    assert captured[1][0]["method"] == "eth_getTransactionReceipt"
    assert captured[1][0]["params"] == [TX_HASH]


def test_get_transaction_receipt_rejects_log_from_another_block(monkeypatch):
    receipt = make_receipt()
    receipt["logs"][0]["blockHash"] = PARENT_HASH
    client, _ = make_client(monkeypatch, ["0x1", receipt])

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="does not belong"):
        client.get_transaction_receipt(TX_HASH)


def test_get_transaction_receipt_rejects_missing_receipt(monkeypatch):
    client, _ = make_client(monkeypatch, ["0x1", None])

    with pytest.raises(ethereum_rpc.EthereumRpcError, match="no transaction receipt"):
        client.get_transaction_receipt(TX_HASH)

def test_bigint_quantity_accepts_maximum_value():
    result = ethereum_rpc._bigint_quantity(
        hex(2**63 - 1),
        "transaction index",
    )

    assert result == 2**63 - 1


def test_bigint_quantity_rejects_value_above_maximum():
    with pytest.raises(
        ethereum_rpc.EthereumRpcError,
        match="out-of-range transaction index",
    ):
        ethereum_rpc._bigint_quantity(
            hex(2**63),
            "transaction index",
        )
