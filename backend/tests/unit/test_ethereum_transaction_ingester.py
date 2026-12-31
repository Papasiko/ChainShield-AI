import copy

import pytest

from app.ingesters.ethereum_block_ingester import EthereumReorgDetected
from app.ingesters.ethereum_rpc import (
    EthereumBlock,
    EthereumLog,
    EthereumTransaction,
    EthereumTransactionReceipt,
)
from app.ingesters.ethereum_transaction_ingester import (
    EthereumTransactionIngestionError,
    _assert_rows_match,
    ingest_ethereum_block_transactions,
)

CHAIN_ID = 1
BLOCK_NUMBER = 100
BLOCK_HASH = "0x" + "a" * 64
PARENT_HASH = "0x" + "b" * 64
TX_HASH = "0x" + "c" * 64
CONTRACT = "0x" + "d" * 40
SENDER = "0x" + "1" * 40
RECIPIENT = "0x" + "2" * 40

TRANSFER_TOPIC = (
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
)
TRANSFER_FROM_TOPIC = "0x" + "0" * 24 + "1" * 40
TRANSFER_TO_TOPIC = "0x" + "0" * 24 + "2" * 40
ERC721_TOKEN_TOPIC = "0x" + "0" * 63 + "1"


class FakeTransaction:
    def __init__(self, connection):
        self.connection = connection
        self.snapshot = None

    async def __aenter__(self):
        self.snapshot = copy.deepcopy(self.connection.state)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self.connection.state = self.snapshot
        return False


class FakeConnection:
    def __init__(self, block_hash=BLOCK_HASH, ingested_at=None):
        self.state = {
            "block": {
                "block_hash": block_hash,
                "transactions_ingested_at": ingested_at,
            },
            "transactions": {},
            "receipts": {},
            "logs": {},
            "transfers": {},
        }
        self.fail_on_table = None

    def transaction(self):
        return FakeTransaction(self)

    async def execute(self, query, *args):
        if "pg_advisory_xact_lock" in query:
            return "SELECT"

        if "UPDATE evm_blocks" in query and "transactions_ingested_at" in query:
            self.state["block"]["transactions_ingested_at"] = "ingested"
            return "UPDATE 1"

        raise AssertionError(f"Unexpected execute query: {query}")

    async def fetchrow(self, query, *args):
        if "transactions_ingested_at" in query and "FOR UPDATE" in query:
            return self.state["block"]

        raise AssertionError(f"Unexpected fetch query: {query}")

    async def fetch(self, query, *args):
        table_mapping = {
            "evm_transactions": ("transactions", 2),
            "evm_transaction_receipts": ("receipts", 2),
            "evm_logs": ("logs", 3),
            "evm_token_transfers": ("transfers", 3),
        }

        for table, (state_key, block_index) in table_mapping.items():
            if f"FROM {table}" in query:
                block_number = args[1]
                return [
                    row
                    for row in self.state[state_key].values()
                    if row[block_index] == block_number
                ]

        raise AssertionError(f"Unexpected fetch query: {query}")

    async def executemany(self, query, args_list):
        table = next(
            (
                name
                for name in ("evm_transactions", "evm_transaction_receipts",
                             "evm_logs", "evm_token_transfers")
                if f"INSERT INTO {name}" in query
            ),
            None,
        )
        if table is None:
            raise AssertionError(f"Unexpected executemany query: {query}")

        if self.fail_on_table == table:
            raise RuntimeError(f"Simulated insert failure: {table}")

        target = {
            "evm_transactions": "transactions",
            "evm_transaction_receipts": "receipts",
            "evm_logs": "logs",
            "evm_token_transfers": "transfers",
        }[table]

        for row in args_list:
            key = row[1] if table in (
                "evm_transactions",
                "evm_transaction_receipts",
            ) else (row[1], row[2])
            self.state[target].setdefault(key, row)

        return None


class FakeAcquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, *args):
        return False


class FakePool:
    def __init__(self, block_hash=BLOCK_HASH, ingested_at=None):
        self.connection = FakeConnection(block_hash, ingested_at)

    def acquire(self):
        return FakeAcquire(self.connection)


class FakeClient:
    def __init__(self, block, receipts):
        self.block = block
        self.receipts = receipts
        self.receipt_calls = []

    def get_block_with_transactions(self, number):
        assert number == self.block.number
        return self.block

    def get_transaction_receipt(self, tx_hash, verify_mainnet=True):
        self.receipt_calls.append((tx_hash, verify_mainnet))
        return self.receipts[tx_hash]


def make_transaction():
    return EthereumTransaction(
        tx_hash=TX_HASH,
        block_number=BLOCK_NUMBER,
        block_hash=BLOCK_HASH,
        transaction_index=0,
        from_address=SENDER,
        to_address=CONTRACT,
        nonce=1,
        gas_limit=100_000,
        value_raw=0,
        input_data="0x",
    )


def make_transfer_log(log_index=0):
    return EthereumLog(
        block_number=BLOCK_NUMBER,
        block_hash=BLOCK_HASH,
        tx_hash=TX_HASH,
        transaction_index=0,
        log_index=log_index,
        contract_address=CONTRACT,
        topics=(TRANSFER_TOPIC, TRANSFER_FROM_TOPIC, TRANSFER_TO_TOPIC),
        data="0x" + format(1250, "064x"),
        removed=False,
    )


def make_erc721_log(log_index=1):
    return EthereumLog(
        block_number=BLOCK_NUMBER,
        block_hash=BLOCK_HASH,
        tx_hash=TX_HASH,
        transaction_index=0,
        log_index=log_index,
        contract_address=CONTRACT,
        topics=(
            TRANSFER_TOPIC,
            TRANSFER_FROM_TOPIC,
            TRANSFER_TO_TOPIC,
            ERC721_TOKEN_TOPIC,
        ),
        data="0x",
        removed=False,
    )


def make_receipt(logs=None, tx_hash=TX_HASH):
    return EthereumTransactionReceipt(
        tx_hash=tx_hash,
        block_number=BLOCK_NUMBER,
        block_hash=BLOCK_HASH,
        transaction_index=0,
        status=1,
        gas_used=50_000,
        cumulative_gas_used=50_000,
        effective_gas_price=2_000_000_000,
        contract_address=None,
        logs=tuple(logs or ()),
    )


def make_client(logs=None, receipt=None):
    transaction = make_transaction()
    block = EthereumBlock(
        number=BLOCK_NUMBER,
        block_hash=BLOCK_HASH,
        parent_hash=PARENT_HASH,
        transactions=(transaction,),
    )
    client = FakeClient(
        block,
        {TX_HASH: receipt or make_receipt(logs)},
    )
    return client


@pytest.mark.asyncio
async def test_ingests_transaction_receipt_logs_and_erc20_transfer():
    pool = FakePool()
    client = make_client(
        logs=[make_transfer_log(), make_erc721_log()]
    )

    result = await ingest_ethereum_block_transactions(
        pool,
        client,
        BLOCK_NUMBER,
    )

    state = pool.connection.state

    assert result.block_number == BLOCK_NUMBER
    assert result.transaction_count == 1
    assert result.receipt_count == 1
    assert result.log_count == 2
    assert result.erc20_transfer_count == 1
    assert result.already_ingested is False

    assert len(state["transactions"]) == 1
    assert len(state["receipts"]) == 1
    assert len(state["logs"]) == 2
    assert len(state["transfers"]) == 1

    transfer = next(iter(state["transfers"].values()))
    assert transfer[5] == CONTRACT
    assert transfer[6] == SENDER
    assert transfer[7] == RECIPIENT
    assert transfer[8] == 1250

    assert state["block"]["transactions_ingested_at"] == "ingested"
    assert client.receipt_calls == [(TX_HASH, False)]


@pytest.mark.asyncio
async def test_repeated_ingestion_is_idempotent():
    pool = FakePool()
    client = make_client(logs=[make_transfer_log()])

    first = await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)
    second = await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    assert first.already_ingested is False
    assert second.already_ingested is True
    assert len(pool.connection.state["transactions"]) == 1
    assert len(pool.connection.state["receipts"]) == 1
    assert len(pool.connection.state["logs"]) == 1
    assert len(pool.connection.state["transfers"]) == 1


@pytest.mark.asyncio
async def test_rejects_receipt_for_different_transaction_without_writes():
    pool = FakePool()
    client = make_client(
        receipt=make_receipt(tx_hash="0x" + "e" * 64)
    )

    with pytest.raises(
        EthereumTransactionIngestionError,
        match="Receipt does not match transaction",
    ):
        await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    state = pool.connection.state
    assert state["transactions"] == {}
    assert state["receipts"] == {}
    assert state["logs"] == {}
    assert state["transfers"] == {}
    assert state["block"]["transactions_ingested_at"] is None


@pytest.mark.asyncio
async def test_rejects_rpc_block_that_conflicts_with_stored_block():
    pool = FakePool(block_hash="0x" + "f" * 64)
    client = make_client(logs=[make_transfer_log()])

    with pytest.raises(
        EthereumReorgDetected,
        match="no longer matches",
    ):
        await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    assert pool.connection.state["transactions"] == {}
    assert pool.connection.state["block"]["transactions_ingested_at"] is None


@pytest.mark.asyncio
async def test_rejects_block_that_has_not_been_ingested():
    pool = FakePool()
    pool.connection.state["block"] = None
    client = make_client(logs=[make_transfer_log()])

    with pytest.raises(
        EthereumTransactionIngestionError,
        match="not stored",
    ):
        await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    assert pool.connection.state["transactions"] == {}
    assert pool.connection.state["receipts"] == {}


@pytest.mark.asyncio
async def test_rolls_back_all_rows_when_database_insert_fails():
    pool = FakePool()
    pool.connection.fail_on_table = "evm_logs"
    client = make_client(logs=[make_transfer_log()])

    with pytest.raises(RuntimeError, match="Simulated insert failure"):
        await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    state = pool.connection.state
    assert state["transactions"] == {}
    assert state["receipts"] == {}
    assert state["logs"] == {}
    assert state["transfers"] == {}
    assert state["block"]["transactions_ingested_at"] is None


@pytest.mark.asyncio
async def test_rejects_removed_log_from_canonical_receipt():
    pool = FakePool()
    removed_log = make_transfer_log()
    removed_log = EthereumLog(
        block_number=removed_log.block_number,
        block_hash=removed_log.block_hash,
        tx_hash=removed_log.tx_hash,
        transaction_index=removed_log.transaction_index,
        log_index=removed_log.log_index,
        contract_address=removed_log.contract_address,
        topics=removed_log.topics,
        data=removed_log.data,
        removed=True,
    )
    client = make_client(logs=[removed_log])

    with pytest.raises(
        EthereumTransactionIngestionError,
        match="removed log",
    ):
        await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    assert pool.connection.state["transactions"] == {}
    assert pool.connection.state["block"]["transactions_ingested_at"] is None

@pytest.mark.parametrize(
    ("table", "changed_index"),
    [
        ("transactions", 5),
        ("receipts", 5),
        ("logs", 8),
        ("transfers", 8),
    ],
)
@pytest.mark.asyncio
async def test_rejects_conflicting_persisted_rows(table, changed_index):
    pool = FakePool()
    client = make_client(logs=[make_transfer_log()])

    await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    state = pool.connection.state
    stored_rows = state[table]
    key = next(iter(stored_rows))
    original_row = stored_rows[key]

    conflicting_row = list(original_row)
    conflicting_row[changed_index] = (
        "0x" + "f" * 40
        if changed_index == 5
        else "0x" + "f" * 64
    )
    stored_rows[key] = tuple(conflicting_row)
    state["block"]["transactions_ingested_at"] = None

    with pytest.raises(
        EthereumTransactionIngestionError,
        match="Persisted data conflict detected in evm_",
    ):
        await ingest_ethereum_block_transactions(pool, client, BLOCK_NUMBER)

    assert stored_rows[key] == tuple(conflicting_row)
    assert state["block"]["transactions_ingested_at"] is None

def test_rejects_duplicate_expected_rows():
    rows = [
        (1, "0xabc", 100),
        (1, "0xabc", 200),
    ]

    with pytest.raises(
        EthereumTransactionIngestionError,
        match="Duplicate expected row",
    ):
        _assert_rows_match("evm_transactions", rows, [], (1,))


def test_rejects_duplicate_persisted_rows():
    rows = [
        (1, "0xabc", 100),
        (1, "0xabc", 100),
    ]

    with pytest.raises(
        EthereumTransactionIngestionError,
        match="Duplicate persisted row",
    ):
        _assert_rows_match("evm_transactions", [(1, "0xabc", 100)], rows, (1,))

