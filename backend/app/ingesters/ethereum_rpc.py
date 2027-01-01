"""Ethereum Mainnet JSON-RPC client for block and transaction ingestion."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_QUANTITY_PATTERN = re.compile(r"^0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)$")
_HASH_PATTERN = re.compile(r"^0x[0-9a-fA-F]{64}$")
_ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]{40}$")
_DATA_PATTERN = re.compile(r"^0x(?:[0-9a-fA-F]{2})*$")
MAX_BLOCK_NUMBER = 2**63 - 1

_RPC_MAX_ATTEMPTS = 3
_RPC_RETRY_BASE_DELAY_SECONDS = 0.25
_RETRYABLE_HTTP_STATUS_CODES = frozenset({
    408, 425, 429, 500, 502, 503, 504,
})


class EthereumRpcError(RuntimeError):
    """Raised when an Ethereum RPC request or response is invalid."""


def _quantity(value: object, field: str) -> int:
    if not isinstance(value, str) or not _QUANTITY_PATTERN.fullmatch(value):
        raise EthereumRpcError(f"Ethereum RPC returned an invalid {field}")
    return int(value, 16)


def _bigint_quantity(value: object, field: str) -> int:
    result = _quantity(value, field)
    if result > MAX_BLOCK_NUMBER:
        raise EthereumRpcError(
            f"Ethereum RPC returned an out-of-range {field}"
        )
    return result


def _hash(value: object, field: str) -> str:
    if not isinstance(value, str) or not _HASH_PATTERN.fullmatch(value):
        raise EthereumRpcError(f"Ethereum RPC returned an invalid {field}")
    return value.lower()


def _address(value: object, field: str) -> str:
    if not isinstance(value, str) or not _ADDRESS_PATTERN.fullmatch(value):
        raise EthereumRpcError(f"Ethereum RPC returned an invalid {field}")
    return value.lower()


def _data(value: object, field: str) -> str:
    if not isinstance(value, str) or not _DATA_PATTERN.fullmatch(value):
        raise EthereumRpcError(f"Ethereum RPC returned invalid hex data for {field}")
    return value.lower()


@dataclass(frozen=True, slots=True)
class EthereumTransaction:
    """Validated transaction included in a mined block."""

    tx_hash: str
    block_number: int
    block_hash: str
    transaction_index: int
    from_address: str
    to_address: str | None
    nonce: int
    gas_limit: int
    value_raw: int
    input_data: str


@dataclass(frozen=True, slots=True)
class EthereumLog:
    """Validated event log emitted by a transaction."""

    block_number: int
    block_hash: str
    tx_hash: str
    transaction_index: int
    log_index: int
    contract_address: str
    topics: tuple[str, ...]
    data: str
    removed: bool


@dataclass(frozen=True, slots=True)
class EthereumTransactionReceipt:
    """Validated execution result and logs for a mined transaction."""

    tx_hash: str
    block_number: int
    block_hash: str
    transaction_index: int
    status: int | None
    gas_used: int
    cumulative_gas_used: int
    effective_gas_price: int | None
    contract_address: str | None
    logs: tuple[EthereumLog, ...]


@dataclass(frozen=True, slots=True)
class EthereumBlock:
    """Validated Ethereum block identity and optional full transactions."""

    number: int
    block_hash: str
    parent_hash: str
    transactions: tuple[EthereumTransaction, ...] = ()


class EthereumRpcClient:
    """Small synchronous JSON-RPC client restricted to Ethereum Mainnet."""

    def __init__(self, rpc_url: str, timeout: float = 10.0) -> None:
        if not rpc_url.strip():
            raise ValueError("Ethereum RPC URL cannot be empty")
        if timeout <= 0:
            raise ValueError("Ethereum RPC timeout must be positive")

        self.rpc_url = rpc_url
        self.timeout = timeout

    def _call(self, method: str, params: list[object]) -> object:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params,
        }
        request = Request(
            self.rpc_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        for attempt in range(_RPC_MAX_ATTEMPTS):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    result = json.loads(response.read().decode("utf-8"))
                break

            except HTTPError as exc:
                if (
                    exc.code not in _RETRYABLE_HTTP_STATUS_CODES
                    or attempt + 1 >= _RPC_MAX_ATTEMPTS
                ):
                    raise EthereumRpcError(
                        f"Ethereum RPC request failed: {method}"
                    ) from exc

                exc.close()

            except json.JSONDecodeError as exc:
                if attempt + 1 >= _RPC_MAX_ATTEMPTS:
                    raise EthereumRpcError(
                        f"Ethereum RPC request failed: {method}"
                    ) from exc

            except (URLError, TimeoutError, OSError) as exc:
                if isinstance(exc, URLError) and not isinstance(
                    exc.reason, (OSError, TimeoutError)
                ):
                    raise EthereumRpcError(
                        f"Ethereum RPC request failed: {method}"
                    ) from exc

                if attempt + 1 >= _RPC_MAX_ATTEMPTS:
                    raise EthereumRpcError(
                        f"Ethereum RPC request failed: {method}"
                    ) from exc

            except (UnicodeError, ValueError) as exc:
                raise EthereumRpcError(
                    f"Ethereum RPC request failed: {method}"
                ) from exc

            time.sleep(_RPC_RETRY_BASE_DELAY_SECONDS * (2 ** attempt))

        if not isinstance(result, dict):
            raise EthereumRpcError(f"Invalid Ethereum RPC response: {method}")
        if result.get("error") is not None:
            raise EthereumRpcError(f"Ethereum RPC returned an error: {method}")
        if "result" not in result:
            raise EthereumRpcError(f"Ethereum RPC response omitted result: {method}")

        return result["result"]

    def verify_mainnet(self) -> None:
        """Reject RPC endpoints that are not connected to Ethereum Mainnet."""
        chain_id = self._call("eth_chainId", [])

        if not isinstance(chain_id, str) or not _QUANTITY_PATTERN.fullmatch(chain_id):
            raise EthereumRpcError("Ethereum RPC returned an invalid chain ID")

        if int(chain_id, 16) != 1:
            raise EthereumRpcError("Configured RPC endpoint is not Ethereum Mainnet")

    @staticmethod
    def _validate_block_number(block_number: int) -> None:
        if isinstance(block_number, bool) or not isinstance(block_number, int):
            raise ValueError("Block number must be an integer")
        if not 0 <= block_number <= MAX_BLOCK_NUMBER:
            raise ValueError("Block number is outside the supported range")

    def get_block_number(self) -> int:
        """Return the latest Ethereum Mainnet block number."""
        self.verify_mainnet()
        block_number = _quantity(self._call("eth_blockNumber", []), "latest block number")

        if block_number > MAX_BLOCK_NUMBER:
            raise EthereumRpcError("Ethereum RPC returned an out-of-range block number")

        return block_number

    def _parse_block(
        self,
        result: object,
        requested_number: int,
        *,
        full_transactions: bool,
    ) -> EthereumBlock:
        if not isinstance(result, dict):
            raise EthereumRpcError("Ethereum RPC returned no block")

        parsed_number = _quantity(result.get("number"), "block number")
        if parsed_number != requested_number:
            raise EthereumRpcError("Ethereum RPC returned a different block number")
        if parsed_number > MAX_BLOCK_NUMBER:
            raise EthereumRpcError("Ethereum RPC returned an out-of-range block number")

        block_hash = _hash(result.get("hash"), "block hash")
        parent_hash = _hash(result.get("parentHash"), "parent hash")

        transactions: tuple[EthereumTransaction, ...] = ()
        if full_transactions:
            raw_transactions = result.get("transactions")
            if not isinstance(raw_transactions, list):
                raise EthereumRpcError("Ethereum RPC returned invalid block transactions")

            parsed_transactions = []
            seen_hashes = set()
            seen_indexes = set()

            for raw in raw_transactions:
                if not isinstance(raw, dict):
                    raise EthereumRpcError(
                        "Ethereum RPC returned a transaction hash instead of a full transaction"
                    )

                tx_hash = _hash(raw.get("hash"), "transaction hash")
                tx_block_number = _quantity(raw.get("blockNumber"), "transaction block number")
                tx_block_hash = _hash(raw.get("blockHash"), "transaction block hash")
                tx_index = _bigint_quantity(
                    raw.get("transactionIndex"),
                    "transaction index",
                )

                if tx_block_number != parsed_number or tx_block_hash != block_hash:
                    raise EthereumRpcError("Transaction does not belong to the requested block")
                if tx_hash in seen_hashes or tx_index in seen_indexes:
                    raise EthereumRpcError("Ethereum RPC returned duplicate block transactions")

                seen_hashes.add(tx_hash)
                seen_indexes.add(tx_index)

                sender = _address(raw.get("from"), "transaction sender")
                recipient_value = raw.get("to")
                recipient = (
                    None
                    if recipient_value is None
                    else _address(recipient_value, "transaction recipient")
                )

                parsed_transactions.append(
                    EthereumTransaction(
                        tx_hash=tx_hash,
                        block_number=tx_block_number,
                        block_hash=tx_block_hash,
                        transaction_index=tx_index,
                        from_address=sender,
                        to_address=recipient,
                        nonce=_quantity(raw.get("nonce"), "transaction nonce"),
                        gas_limit=_quantity(raw.get("gas"), "transaction gas limit"),
                        value_raw=_quantity(raw.get("value"), "transaction value"),
                        input_data=_data(raw.get("input"), "transaction input"),
                    )
                )

            transactions = tuple(parsed_transactions)

        return EthereumBlock(
            number=parsed_number,
            block_hash=block_hash,
            parent_hash=parent_hash,
            transactions=transactions,
        )

    def get_block(self, block_number: int) -> EthereumBlock:
        """Fetch block identity without transaction bodies."""
        self._validate_block_number(block_number)
        self.verify_mainnet()
        result = self._call(
            "eth_getBlockByNumber",
            [hex(block_number), False],
        )
        return self._parse_block(result, block_number, full_transactions=False)

    def get_block_with_transactions(self, block_number: int) -> EthereumBlock:
        """Fetch a block with its full transaction objects."""
        self._validate_block_number(block_number)
        self.verify_mainnet()
        result = self._call(
            "eth_getBlockByNumber",
            [hex(block_number), True],
        )
        return self._parse_block(result, block_number, full_transactions=True)

    def get_transaction_receipt(
        self,
        tx_hash: str,
        *,
        verify_mainnet: bool = True,
    ) -> EthereumTransactionReceipt:
        """Fetch a receipt; callers processing a verified block may skip repeat chain checks."""
        normalized_hash = _hash(tx_hash, "requested transaction hash")
        if verify_mainnet:
            self.verify_mainnet()

        result = self._call("eth_getTransactionReceipt", [normalized_hash])
        if not isinstance(result, dict):
            raise EthereumRpcError("Ethereum RPC returned no transaction receipt")

        returned_hash = _hash(result.get("transactionHash"), "receipt transaction hash")
        if returned_hash != normalized_hash:
            raise EthereumRpcError("Ethereum RPC returned a receipt for a different transaction")

        block_number = _quantity(result.get("blockNumber"), "receipt block number")
        if block_number > MAX_BLOCK_NUMBER:
            raise EthereumRpcError("Ethereum RPC returned an out-of-range receipt block number")

        block_hash = _hash(result.get("blockHash"), "receipt block hash")
        transaction_index = _bigint_quantity(
            result.get("transactionIndex"),
            "receipt transaction index",
        )
        gas_used = _quantity(result.get("gasUsed"), "receipt gas used")
        cumulative_gas_used = _quantity(
            result.get("cumulativeGasUsed"),
            "receipt cumulative gas used",
        )

        raw_status = result.get("status")
        status = None if raw_status is None else _quantity(raw_status, "receipt status")
        if status not in (None, 0, 1):
            raise EthereumRpcError("Ethereum RPC returned an invalid receipt status")

        raw_effective_gas_price = result.get("effectiveGasPrice")
        effective_gas_price = (
            None
            if raw_effective_gas_price is None
            else _quantity(raw_effective_gas_price, "effective gas price")
        )

        raw_contract_address = result.get("contractAddress")
        contract_address = (
            None
            if raw_contract_address is None
            else _address(raw_contract_address, "receipt contract address")
        )

        raw_logs = result.get("logs")
        if not isinstance(raw_logs, list):
            raise EthereumRpcError("Ethereum RPC returned invalid receipt logs")

        logs = []
        seen_log_indexes = set()

        for raw_log in raw_logs:
            if not isinstance(raw_log, dict):
                raise EthereumRpcError("Ethereum RPC returned an invalid log")

            log_tx_hash = _hash(raw_log.get("transactionHash"), "log transaction hash")
            log_block_hash = _hash(raw_log.get("blockHash"), "log block hash")
            log_block_number = _quantity(raw_log.get("blockNumber"), "log block number")
            log_tx_index = _bigint_quantity(raw_log.get("transactionIndex"), "log transaction index")
            log_index = _bigint_quantity(raw_log.get("logIndex"), "log index")

            if (
                log_tx_hash != normalized_hash
                or log_block_hash != block_hash
                or log_block_number != block_number
                or log_tx_index != transaction_index
            ):
                raise EthereumRpcError("Log does not belong to its transaction receipt")
            if log_index in seen_log_indexes:
                raise EthereumRpcError("Ethereum RPC returned duplicate log indexes")

            seen_log_indexes.add(log_index)

            raw_topics = raw_log.get("topics")
            if not isinstance(raw_topics, list) or len(raw_topics) > 4:
                raise EthereumRpcError("Ethereum RPC returned invalid log topics")

            topics = tuple(_hash(topic, "log topic") for topic in raw_topics)
            removed = raw_log.get("removed", False)
            if not isinstance(removed, bool):
                raise EthereumRpcError("Ethereum RPC returned an invalid log removed flag")

            logs.append(
                EthereumLog(
                    block_number=log_block_number,
                    block_hash=log_block_hash,
                    tx_hash=log_tx_hash,
                    transaction_index=log_tx_index,
                    log_index=log_index,
                    contract_address=_address(raw_log.get("address"), "log contract address"),
                    topics=topics,
                    data=_data(raw_log.get("data"), "log data"),
                    removed=removed,
                )
            )

        return EthereumTransactionReceipt(
            tx_hash=returned_hash,
            block_number=block_number,
            block_hash=block_hash,
            transaction_index=transaction_index,
            status=status,
            gas_used=gas_used,
            cumulative_gas_used=cumulative_gas_used,
            effective_gas_price=effective_gas_price,
            contract_address=contract_address,
            logs=tuple(logs),
        )
