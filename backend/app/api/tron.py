"""Read-only TRON USDT blacklist screening."""

import asyncio
import hashlib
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

TRON_USDT_CONTRACT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
TRON_USDT_CONTRACT_SOURCE = "https://tether.to/en/supported-protocols/"
TRONSCAN_CONTRACT_SOURCE = f"https://tronscan.org/#/contract/{TRON_USDT_CONTRACT}"
BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class TronFreezeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    address: str = Field(min_length=34, max_length=34)

    @field_validator("address")
    @classmethod
    def validate_tron_address(cls, value: str) -> str:
        try:
            decoded = _base58_decode(value)
        except ValueError as exc:
            raise ValueError("Invalid TRON Base58Check address") from exc
        if len(decoded) != 25 or decoded[0] != 0x41:
            raise ValueError("Address must be a mainnet TRON address")
        payload, checksum = decoded[:-4], decoded[-4:]
        expected = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
        if checksum != expected:
            raise ValueError("Invalid TRON address checksum")
        return value


def _base58_decode(value: str) -> bytes:
    number = 0
    for character in value:
        try:
            digit = BASE58_ALPHABET.index(character)
        except ValueError as exc:
            raise ValueError("Invalid Base58 character") from exc
        number = number * 58 + digit
    body = number.to_bytes((number.bit_length() + 7) // 8, "big") if number else b""
    leading_zeroes = len(value) - len(value.lstrip("1"))
    return b"\x00" * leading_zeroes + body


def _call_tron_constant_contract(rpc_url: str, api_key: str | None, address: str, timeout: float) -> bool:
    decoded = _base58_decode(address)
    address_hex = decoded[1:21].hex()
    parameter = address_hex.rjust(64, "0")
    payload = {
        "owner_address": address,
        "contract_address": TRON_USDT_CONTRACT,
        "function_selector": "getBlackListStatus(address)",
        "parameter": parameter,
        "visible": True,
    }
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["TRON-PRO-API-KEY"] = api_key
    request = URLRequest(
        f"{rpc_url.rstrip('/')}/wallet/triggerconstantcontract",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("TRON RPC request failed") from exc

    if result.get("result", {}).get("result") is not True:
        raise RuntimeError("TRON node did not complete the read-only contract call")
    transaction_returns = result.get("transaction", {}).get("ret", [])
    if transaction_returns and transaction_returns[0].get("ret") == "FAILED":
        raise RuntimeError("USDT contract read-only call failed")
    values = result.get("constant_result") or []
    if not values or not re.fullmatch(r"[0-9a-fA-F]{64}", values[0]):
        raise RuntimeError("TRON node returned an invalid contract result")
    decoded_bool = int(values[0], 16)
    if decoded_bool not in (0, 1):
        raise RuntimeError("USDT contract returned an invalid blacklist flag")
    return decoded_bool == 1


async def query_usdt_blacklist(request: Request, address: str) -> bool:
    settings = request.app.state.settings
    return await asyncio.to_thread(
        _call_tron_constant_contract,
        settings.tron_rpc_url,
        settings.tron_api_key.get_secret_value() or None,
        address,
        settings.tron_rpc_timeout_seconds,
    )


class TronFreezeResponse(BaseModel):
    check_id: str
    network: Literal["TRON_MAINNET"]
    address: str
    asset: Literal["USDT"]
    contract_address: str
    status: Literal["BLACKLISTED", "NOT_BLACKLISTED"]
    checked_at: datetime
    check_type: Literal["LIVE_READ_ONLY_CONTRACT_QUERY"]
    official_source: str
    contract_explorer: str
    interpretation: str


@router.post("/tron-usdt-freeze", response_model=TronFreezeResponse, summary="Check TRON USDT blacklist status")
async def check_tron_usdt_freeze(payload: TronFreezeRequest, request: Request) -> TronFreezeResponse:
    try:
        blacklisted = await query_usdt_blacklist(request, payload.address)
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
                (id, chain_key, address, status_code, checked_at, source_contract)
            VALUES ($1, 'tron-mainnet', $2, $3, $4, $5)
            """,
            check_id,
            payload.address,
            status,
            checked_at,
            TRON_USDT_CONTRACT,
        )

    interpretation = (
        "The official TRON USDT contract currently reports this address as blacklisted. "
        "This status applies to USDT on TRON only; it is not proof of an official sanctions designation."
        if blacklisted
        else "The official TRON USDT contract currently reports this address as not blacklisted. "
        "This is not a sanctions clearance and does not describe other assets or networks."
    )
    return TronFreezeResponse(
        check_id=str(check_id),
        network="TRON_MAINNET",
        address=payload.address,
        asset="USDT",
        contract_address=TRON_USDT_CONTRACT,
        status=status,
        checked_at=checked_at,
        check_type="LIVE_READ_ONLY_CONTRACT_QUERY",
        official_source=TRON_USDT_CONTRACT_SOURCE,
        contract_explorer=TRONSCAN_CONTRACT_SOURCE,
        interpretation=interpretation,
    )
