"""Read-only API for indexed Ethereum Mainnet data."""

import re
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

router = APIRouter(prefix="/v1/ethereum", tags=["Ethereum indexed data"])

ETHEREUM_MAINNET_CHAIN_ID = 1
EVM_ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]{40}$")


class EthereumIngestionStatusResponse(BaseModel):
    network: Literal["ETHEREUM_MAINNET"] = "ETHEREUM_MAINNET"
    chain_id: int = ETHEREUM_MAINNET_CHAIN_ID
    enabled: bool
    first_block_number: int | None
    latest_block_number: int | None
    latest_block_hash: str | None
    total_blocks: int
    processed_blocks: int
    pending_transaction_blocks: int
    total_transactions: int
    total_receipts: int
    total_logs: int
    total_token_transfers: int


class EthereumTransactionItem(BaseModel):
    tx_hash: str
    block_number: int
    block_hash: str
    transaction_index: int
    from_address: str
    to_address: str | None
    nonce: str
    gas_limit: str
    value_raw: str
    input_data: str
    observed_at: datetime
    receipt_status: int | None
    gas_used: str | None
    token_transfer_count: int


class EthereumTransactionsResponse(BaseModel):
    network: Literal["ETHEREUM_MAINNET"] = "ETHEREUM_MAINNET"
    chain_id: int = ETHEREUM_MAINNET_CHAIN_ID
    total: int
    limit: int
    offset: int
    items: list[EthereumTransactionItem]


INGESTION_STATUS_SQL = """
SELECT
    COUNT(*) AS total_blocks,
    MIN(block_number) AS first_block_number,
    MAX(block_number) AS latest_block_number,
    (SELECT block_hash FROM evm_blocks AS latest WHERE latest.chain_id = $1 ORDER BY latest.block_number DESC LIMIT 1) AS latest_block_hash,
    COUNT(*) FILTER (
        WHERE transactions_ingested_at IS NOT NULL
    ) AS processed_blocks,
    COUNT(*) FILTER (
        WHERE transactions_ingested_at IS NULL
    ) AS pending_transaction_blocks,
    (SELECT COUNT(*) FROM evm_transactions WHERE chain_id = $1)
        AS total_transactions,
    (SELECT COUNT(*) FROM evm_transaction_receipts WHERE chain_id = $1)
        AS total_receipts,
    (SELECT COUNT(*) FROM evm_logs WHERE chain_id = $1)
        AS total_logs,
    (SELECT COUNT(*) FROM evm_token_transfers WHERE chain_id = $1)
        AS total_token_transfers
FROM evm_blocks
WHERE chain_id = $1
"""

TRANSACTION_COUNT_SQL = """
SELECT COUNT(*)
FROM evm_transactions
WHERE chain_id = $1
  AND ($2::TEXT IS NULL OR from_address = $2 OR to_address = $2)
"""

TRANSACTIONS_SQL = """
SELECT
    t.tx_hash,
    t.block_number,
    t.block_hash,
    t.transaction_index,
    t.from_address,
    t.to_address,
    t.nonce::TEXT AS nonce,
    t.gas_limit::TEXT AS gas_limit,
    t.value_raw::TEXT AS value_raw,
    t.input_data,
    t.observed_at,
    r.status AS receipt_status,
    r.gas_used::TEXT AS gas_used,
    (
        SELECT COUNT(*)
        FROM evm_token_transfers AS transfers
        WHERE transfers.chain_id = t.chain_id
          AND transfers.tx_hash = t.tx_hash
    ) AS token_transfer_count
FROM evm_transactions AS t
LEFT JOIN evm_transaction_receipts AS r
    ON r.chain_id = t.chain_id
   AND r.tx_hash = t.tx_hash
WHERE t.chain_id = $1
  AND ($2::TEXT IS NULL OR t.from_address = $2 OR t.to_address = $2)
ORDER BY t.block_number DESC, t.transaction_index DESC
LIMIT $3 OFFSET $4
"""


@router.get(
    "/ingestion/status",
    response_model=EthereumIngestionStatusResponse,
    summary="Get Ethereum ingestion status",
)
async def get_ethereum_ingestion_status(
    request: Request,
) -> EthereumIngestionStatusResponse:
    pool = request.app.state.db_pool
    settings = request.app.state.settings

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            INGESTION_STATUS_SQL,
            ETHEREUM_MAINNET_CHAIN_ID,
        )

    if row is None:
        raise HTTPException(
            status_code=503,
            detail="Ethereum ingestion status is unavailable",
        )

    return EthereumIngestionStatusResponse(
        enabled=settings.ethereum_ingestion_enabled,
        **dict(row),
    )


@router.get(
    "/transactions",
    response_model=EthereumTransactionsResponse,
    summary="List indexed Ethereum transactions",
)
async def list_ethereum_transactions(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    address: str | None = Query(default=None),
) -> EthereumTransactionsResponse:
    if address is not None:
        if not EVM_ADDRESS_PATTERN.fullmatch(address):
            raise HTTPException(
                status_code=422,
                detail="Address must be a 42-character 0x-prefixed EVM address",
            )
        address = address.lower()

    pool = request.app.state.db_pool

    async with pool.acquire() as connection:
        total = await connection.fetchval(
            TRANSACTION_COUNT_SQL,
            ETHEREUM_MAINNET_CHAIN_ID,
            address,
        )
        rows = await connection.fetch(
            TRANSACTIONS_SQL,
            ETHEREUM_MAINNET_CHAIN_ID,
            address,
            limit,
            offset,
        )

    return EthereumTransactionsResponse(
        total=int(total or 0),
        limit=limit,
        offset=offset,
        items=[EthereumTransactionItem(**dict(row)) for row in rows],
    )
