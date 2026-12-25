"""Ethereum Mainnet JSON-RPC client for block ingestion."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_QUANTITY_PATTERN = re.compile(r"^0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)$")
_HASH_PATTERN = re.compile(r"^0x[0-9a-fA-F]{64}$")
MAX_BLOCK_NUMBER = 2**63 - 1


class EthereumRpcError(RuntimeError):
    """Raised when an Ethereum RPC request or response is invalid."""


@dataclass(frozen=True, slots=True)
class EthereumBlock:
    """Validated Ethereum block identity and parent information."""

    number: int
    block_hash: str
    parent_hash: str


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

        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            raise EthereumRpcError(f"Ethereum RPC request failed: {method}") from exc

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

    def get_block_number(self) -> int:
        """Return the latest Ethereum Mainnet block number."""
        self.verify_mainnet()
        result = self._call("eth_blockNumber", [])

        if not isinstance(result, str) or not _QUANTITY_PATTERN.fullmatch(result):
            raise EthereumRpcError("Ethereum RPC returned an invalid latest block number")

        block_number = int(result, 16)
        if block_number > MAX_BLOCK_NUMBER:
            raise EthereumRpcError("Ethereum RPC returned an out-of-range block number")

        return block_number

    def get_block(self, block_number: int) -> EthereumBlock:
        """Fetch and validate a block by number, without transaction bodies."""
        if isinstance(block_number, bool) or not isinstance(block_number, int):
            raise ValueError("Block number must be an integer")
        if not 0 <= block_number <= MAX_BLOCK_NUMBER:
            raise ValueError("Block number is outside the supported range")

        self.verify_mainnet()
        result = self._call(
            "eth_getBlockByNumber",
            [hex(block_number), False],
        )

        if not isinstance(result, dict):
            raise EthereumRpcError("Ethereum RPC returned no block")

        returned_number = result.get("number")
        block_hash = result.get("hash")
        parent_hash = result.get("parentHash")

        if (
            not isinstance(returned_number, str)
            or not _QUANTITY_PATTERN.fullmatch(returned_number)
        ):
            raise EthereumRpcError("Ethereum RPC returned an invalid block number")

        parsed_number = int(returned_number, 16)
        if parsed_number != block_number:
            raise EthereumRpcError("Ethereum RPC returned a different block number")

        if not isinstance(block_hash, str) or not _HASH_PATTERN.fullmatch(block_hash):
            raise EthereumRpcError("Ethereum RPC returned an invalid block hash")

        if not isinstance(parent_hash, str) or not _HASH_PATTERN.fullmatch(parent_hash):
            raise EthereumRpcError("Ethereum RPC returned an invalid parent hash")

        return EthereumBlock(
            number=parsed_number,
            block_hash=block_hash.lower(),
            parent_hash=parent_hash.lower(),
        )
