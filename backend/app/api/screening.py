from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

router = APIRouter(prefix="/v1/screening", tags=["wallet screening"])


class WalletScreeningRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chain_id: int = Field(gt=0, description="EVM chain ID")
    address: str = Field(min_length=42, max_length=42, description="0x-prefixed 20-byte EVM address")

    @field_validator("address")
    @classmethod
    def validate_evm_address(cls, value: str) -> str:
        if len(value) != 42 or not value.startswith(("0x", "0X")):
            raise ValueError("Address must be a 0x-prefixed 20-byte EVM address")
        try:
            int(value[2:], 16)
        except ValueError as exc:
            raise ValueError("Address must contain exactly 40 hexadecimal characters") from exc
        return value


class MatchSource(BaseModel):
    source_code: str
    source_name: str
    jurisdiction: str
    source_version: str
    entity_name: str
    entity_type: str
    program: str | None
    source_entry_id: str | None
    imported_at: datetime
    official_url: str | None = None
    snapshot_sha256: str | None = None


class SnapshotCoverage(BaseModel):
    source_code: str
    source_version: str
    snapshot_sha256: str | None
    imported_at: datetime


class ScreeningCoverage(BaseModel):
    official_snapshots_loaded: int
    latest_snapshot_imported_at: datetime | None
    snapshots: list[SnapshotCoverage]
    exact_direct_address_match: bool = True
    graph_exposure_checked: bool = False


class WalletScreeningResponse(BaseModel):
    screening_id: str
    chain_id: int
    address: str
    normalized_address: str
    result: Literal["OFFICIAL_SANCTIONS_MATCH", "NO_KNOWN_MATCH"]
    checked_at: datetime
    engine_version: str
    matched_records: list[MatchSource]
    coverage: ScreeningCoverage
    interpretation: str


@router.post("/wallet", response_model=WalletScreeningResponse, summary="Screen an EVM wallet address")
async def screen_wallet(payload: WalletScreeningRequest, request: Request) -> WalletScreeningResponse:
    pool = request.app.state.db_pool
    normalized = payload.address.lower()
    screening_id = uuid4()

    async with pool.acquire() as connection:
        async with connection.transaction(isolation="repeatable_read"):
            # Fetch all required fields without filtering by is_enabled in SQL
            chain = await connection.fetchrow(
                "SELECT chain_id, network_family, is_enabled FROM supported_chains WHERE chain_id = $1",
                payload.chain_id,
            )

            # Check 1: Chain not found OR disabled → HTTP 404
            if chain is None or not chain["is_enabled"]:
                raise HTTPException(status_code=404, detail="Unsupported or disabled chain_id")

            # Check 2: Network family must be EVM → HTTP 400
            if chain["network_family"] != "EVM":
                raise HTTPException(
                    status_code=400,
                    detail=f"Wallet screening requires EVM network family; requested chain '{chain['network_family']}' is not supported for wallet screening"
                )

            rows = await connection.fetch(
                """
                SELECT
                    src.source_code,
                    src.display_name AS source_name,
                    src.jurisdiction,
                    snap.source_version,
                    src.official_url,
                    snap.sha256 AS snapshot_sha256,
                    ent.entity_name,
                    ent.entity_type,
                    ent.program,
                    wa.source_entry_id,
                    snap.imported_at
                FROM sanctioned_wallet_addresses AS wa
                JOIN sanctioned_entities AS ent ON ent.id = wa.entity_id
                JOIN sanctions_snapshots AS snap ON snap.id = ent.snapshot_id
                JOIN sanctions_sources AS src ON src.id = snap.source_id
                WHERE wa.chain_id = $1
                  AND wa.normalized_address = $2
                  AND snap.status = 'ACTIVE'
                  AND src.is_official = TRUE
                  AND src.is_enabled = TRUE
                ORDER BY snap.imported_at DESC, src.source_code
                """,
                payload.chain_id,
                normalized,
            )
            coverage_rows = await connection.fetch(
                """
                SELECT DISTINCT snap.id AS snapshot_id,
                       src.source_code,
                       snap.source_version,
                       snap.sha256 AS snapshot_sha256,
                       snap.imported_at
                FROM sanctions_snapshots AS snap
                JOIN sanctions_sources AS src ON src.id = snap.source_id
                JOIN sanctioned_entities AS ent ON ent.snapshot_id = snap.id
                JOIN sanctioned_wallet_addresses AS wa ON wa.entity_id = ent.id AND wa.chain_id = $1
                WHERE snap.status = 'ACTIVE'
                  AND src.is_official = TRUE
                  AND src.is_enabled = TRUE
                ORDER BY snap.imported_at DESC, src.source_code
                """,
                payload.chain_id,
            )

            result: Literal["OFFICIAL_SANCTIONS_MATCH", "NO_KNOWN_MATCH"] = "OFFICIAL_SANCTIONS_MATCH" if rows else "NO_KNOWN_MATCH"
            checked_at = datetime.now(UTC)
            snapshot_ids = [row["snapshot_id"] for row in coverage_rows]
            await connection.execute(
                """
                INSERT INTO wallet_screenings
                    (id, chain_id, address, normalized_address, result_code,
                     matched_record_count, checked_snapshot_ids, checked_at, engine_version)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                screening_id,
                payload.chain_id,
                payload.address,
                normalized,
                result,
                len(rows),
                snapshot_ids,
                checked_at,
                request.app.state.settings.app_version,
            )
    matches = [MatchSource(**dict(row)) for row in rows]
    snapshots_loaded = len(coverage_rows)
    latest_imported_at = max((row["imported_at"] for row in coverage_rows), default=None)
    snapshot_coverage = [
        SnapshotCoverage(
            source_code=row["source_code"],
            source_version=row["source_version"],
            snapshot_sha256=row["snapshot_sha256"],
            imported_at=row["imported_at"],
        )
        for row in coverage_rows
    ]
    if rows:
        interpretation = (
            "A direct address match exists in an active official sanctions snapshot. "
            "Verify the source record and applicable jurisdiction before any decision."
        )
    elif snapshots_loaded == 0:
        interpretation = (
            "No direct match was found, but this instance has no active official sanctions snapshots. "
            "This is an unverified result, not a clean-wallet determination."
        )
    else:
        interpretation = (
            "No direct match was found in the active official sanctions snapshots loaded by this instance. "
            "This does not establish that the wallet is risk-free."
        )

    return WalletScreeningResponse(
        screening_id=str(screening_id),
        chain_id=payload.chain_id,
        address=payload.address,
        normalized_address=normalized,
        result=result,
        checked_at=checked_at,
        engine_version=request.app.state.settings.app_version,
        matched_records=matches,
        coverage=ScreeningCoverage(
            official_snapshots_loaded=snapshots_loaded,
            latest_snapshot_imported_at=latest_imported_at,
            snapshots=snapshot_coverage,
        ),
        interpretation=interpretation,
    )
