"""Read-only Ethereum USDT blacklist screening."""

import asyncio
import json
import re
from datetime import UTC, datetime
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request as URLRequest
from urllib.request import urlopen
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

router = APIRouter(prefix="/v1/screening", tags=["USDT issuer status"])

ETHEREUM_USDT_CONTRACT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
ETHEREUM_USDT_BLACKLIST_SELECTOR = "0xe47d6060"  # isBlackListed(address)
ETHEREUM_USDT_CONTRACT_SOURCE = "https://tether.to/en/supported-protocols/"
ETHERSCAN_CONTRACT_SOURCE = f"https://etherscan.io/token/{ETHEREUM_USDT_CONTRACT}"
EVM_ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]{40}$")
HEX_QUANTITY_PATTERN = re.compile(r"^0x[0-9a-fA-F]{1,16}$")
HEX_WORD_PATTERN = re.compile(r"^0x[0-9a-fA-F]{64}$")


class EthereumFreezeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    address: str = Field(min_length=42, max_length=42)

    @field_validator("address")
    @classmethod
    def validate_evm_address(cls, value: str) -> str:
        if not EVM_ADDRESS_PATTERN.fullmatch(value):
            raise ValueError("Address must be a 42-character 0x-prefixed EVM address")
        return value


def _ethereum_rpc_call(rpc_url: str, method: str, params: list[object], timeout: float) -> object:
    payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    request = URLRequest(
        rpc_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        raise RuntimeError(f"Ethereum RPC request failed: {method}") from exc

    if not isinstance(result, dict):
        raise RuntimeError(f"Ethereum RPC returned an invalid response: {method}")
    if result.get("error") is not None:
        raise RuntimeError(f"Ethereum RPC returned an error: {method}")
    if "result" not in result:
        raise RuntimeError(f"Ethereum RPC response omitted result: {method}")
    return result["result"]


def _call_ethereum_usdt_blacklist(
    rpc_url: str, address: str, timeout: float
) -> tuple[bool, int]:
    """Verify Ethereum Mainnet, then read blacklist state at a pinned block using JSON-RPC."""
    chain_id_hex = _ethereum_rpc_call(rpc_url, "eth_chainId", [], timeout)
    if not isinstance(chain_id_hex, str) or not HEX_QUANTITY_PATTERN.fullmatch(chain_id_hex):
        raise RuntimeError("Ethereum RPC returned an invalid chain ID")
    if int(chain_id_hex, 16) != 1:
        raise RuntimeError("Configured Ethereum RPC endpoint is not connected to Ethereum Mainnet")

    block_hex = _ethereum_rpc_call(rpc_url, "eth_blockNumber", [], timeout)
    if not isinstance(block_hex, str) or not HEX_QUANTITY_PATTERN.fullmatch(block_hex):
        raise RuntimeError("Ethereum RPC returned an invalid block number")

    block_number = int(block_hex, 16)
    if block_number > 2**63 - 1:
        raise RuntimeError("Ethereum block number exceeds the supported audit range")

    calldata = ETHEREUM_USDT_BLACKLIST_SELECTOR + address[2:].lower().rjust(64, "0")
    call_result = _ethereum_rpc_call(
        rpc_url,
        "eth_call",
        [{"to": ETHEREUM_USDT_CONTRACT, "data": calldata}, hex(block_number)],
        timeout,
    )
    if not isinstance(call_result, str) or not HEX_WORD_PATTERN.fullmatch(call_result):
        raise RuntimeError("Ethereum USDT contract returned an invalid blacklist result")

    flag = int(call_result, 16)
    if flag not in (0, 1):
        raise RuntimeError("Ethereum USDT contract returned an invalid blacklist flag")
    return flag == 1, block_number


async def query_ethereum_usdt_blacklist(request: Request, address: str) -> tuple[bool, int]:
    settings = request.app.state.settings
    return await asyncio.to_thread(
        _call_ethereum_usdt_blacklist,
        settings.ethereum_rpc_url,
        address,
        settings.ethereum_rpc_timeout_seconds,
    )


class EthereumFreezeResponse(BaseModel):
    check_id: str
    network: Literal["ETHEREUM_MAINNET"]
    address: str
    asset: Literal["USDT"]
    contract_address: str
    status: Literal["BLACKLISTED", "NOT_BLACKLISTED"]
    checked_at: datetime
    block_number: int
    check_type: Literal["LIVE_READ_ONLY_CONTRACT_QUERY"]
    official_source: str
    contract_explorer: str
    interpretation: str


@router.post(
    "/ethereum-usdt-freeze",
    response_model=EthereumFreezeResponse,
    summary="Check Ethereum USDT blacklist status",
)
async def check_ethereum_usdt_freeze(
    payload: EthereumFreezeRequest, request: Request
) -> EthereumFreezeResponse:
    try:
        blacklisted, block_number = await query_ethereum_usdt_blacklist(request, payload.address)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    checked_at = datetime.now(UTC)
    status: Literal["BLACKLISTED", "NOT_BLACKLISTED"] = "BLACKLISTED" if blacklisted else "NOT_BLACKLISTED"
    check_id = uuid4()
    pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO usdt_freeze_checks
                (id, chain_key, address, status_code, checked_at, block_number, source_contract)
            VALUES ($1, 'ethereum-mainnet', $2, $3, $4, $5, $6)
            """,
            check_id,
            payload.address,
            status,
            checked_at,
            block_number,
            ETHEREUM_USDT_CONTRACT,
        )

    interpretation = (
        "The official Ethereum USDT contract reports this address as blacklisted at the recorded block. "
        "This status applies to USDT on Ethereum only; it is not proof of an official sanctions designation."
        if blacklisted
        else "The official Ethereum USDT contract reports this address as not blacklisted at the recorded block. "
        "This is not a sanctions clearance and does not describe other assets or networks."
    )
    return EthereumFreezeResponse(
        check_id=str(check_id),
        network="ETHEREUM_MAINNET",
        address=payload.address,
        asset="USDT",
        contract_address=ETHEREUM_USDT_CONTRACT,
        status=status,
        checked_at=checked_at,
        block_number=block_number,
        check_type="LIVE_READ_ONLY_CONTRACT_QUERY",
        official_source=ETHEREUM_USDT_CONTRACT_SOURCE,
        contract_explorer=ETHERSCAN_CONTRACT_SOURCE,
        interpretation=interpretation,
    )
