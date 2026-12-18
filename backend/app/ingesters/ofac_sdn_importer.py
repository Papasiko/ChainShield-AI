"""Transactional PostgreSQL importer for the legacy OFAC SDN publication.

The XML parser is deliberately kept separate from database writes. A snapshot
header is created first, while all entity/address rows are inserted in one
transaction. A failed stage therefore never leaves a partially populated
snapshot that could be activated accidentally.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any

from app.ingesters.ofac_sdn_parser import (
    ETHEREUM_MAINNET_CHAIN_ID,
    OfacSdnEntity,
    OfacSdnXmlParser,
)

OFAC_SOURCE_CODE = "OFAC_SDN"
OFAC_SOURCE_NAME = "OFAC Specially Designated Nationals (SDN) List"
OFAC_JURISDICTION = "US"
OFAC_OFFICIAL_URL = (
    "https://sanctionslistservice.ofac.treas.gov/"
    "api/PublicationPreview/exports/SDN.XML"
)
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DEFAULT_BATCH_SIZE = 500


class OfacImportError(RuntimeError):
    """Raised when an OFAC snapshot cannot be staged or activated safely."""


@dataclass(frozen=True, slots=True)
class OfacImportReport:
    source_id: int | None
    snapshot_id: int | None
    source_code: str
    source_version: str
    snapshot_status: str
    publish_date: str
    sha256: str
    record_count: int
    entity_count: int
    eth_identifier_count: int
    entities_with_eth_addresses: int
    shared_eth_address_count: int
    dry_run: bool = False
    already_existed: bool = False


@dataclass(frozen=True, slots=True)
class OfacActivationReport:
    source_id: int
    snapshot_id: int
    previous_active_snapshot_id: int | None
    snapshot_status: str
    record_count: int
    eth_address_count: int


def calculate_sha256(path: str | Path) -> str:
    """Calculate a file's SHA-256 without loading it into memory."""
    digest = hashlib.sha256()
    try:
        with Path(path).open("rb") as source:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
    except OSError as exc:
        raise OfacImportError(f"Cannot read OFAC XML file for hashing: {exc}") from exc
    return digest.hexdigest()


def _validate_expected_sha256(actual: str, expected: str | None) -> None:
    if expected is None:
        return
    normalized = expected.strip().lower()
    if not _SHA256_RE.fullmatch(normalized):
        raise OfacImportError("expected_sha256 must contain exactly 64 hexadecimal characters")
    if not hmac.compare_digest(actual, normalized):
        raise OfacImportError(
            f"Downloaded file SHA-256 does not match expected value: {actual}"
        )


def inspect_ofac_sdn_file(
    xml_path: str | Path,
    *,
    expected_sha256: str | None = None,
) -> OfacImportReport:
    """Validate the entire XML and return an import preview without DB writes."""
    digest = calculate_sha256(xml_path)
    _validate_expected_sha256(digest, expected_sha256)

    parser = OfacSdnXmlParser(xml_path)
    metadata = parser.read_metadata()
    for _entity in parser.iter_entities():
        pass

    stats = parser.stats
    if stats is None or not stats.finalized:
        raise OfacImportError("OFAC parser did not finalize its validation pass")
    if stats.duplicate_eth_addresses_within_entity:
        raise OfacImportError(
            "The XML contains duplicate ETH identifiers within an entity; "
            "the current database uniqueness constraint cannot preserve them"
        )

    return OfacImportReport(
        source_id=None,
        snapshot_id=None,
        source_code=OFAC_SOURCE_CODE,
        source_version=f"{metadata.publish_date.isoformat()}-{digest}",
        snapshot_status="VALIDATED",
        publish_date=metadata.publish_date.isoformat(),
        sha256=digest,
        record_count=stats.parsed_record_count,
        entity_count=stats.parsed_record_count,
        eth_identifier_count=stats.eth_identifier_count,
        entities_with_eth_addresses=stats.entities_with_eth_addresses,
        shared_eth_address_count=stats.shared_eth_address_count,
        dry_run=True,
    )


async def _fetch_count(connection: Any, query: str, *args: Any) -> int:
    value = await connection.fetchval(query, *args)
    return int(value or 0)


async def _insert_entity_batch(
    connection: Any,
    snapshot_id: int,
    entities: Sequence[OfacSdnEntity],
) -> dict[str, int]:
    payload = [
        {
            "external_id": entity.external_id,
            "entity_name": entity.entity_name,
            "entity_type": entity.entity_type,
            "program": entity.program,
            "raw_record": entity.raw_record,
        }
        for entity in entities
    ]
    rows = await connection.fetch(
        """
        WITH input_rows AS (
            SELECT *
            FROM jsonb_to_recordset($2::jsonb) AS item(
                external_id TEXT,
                entity_name TEXT,
                entity_type TEXT,
                program TEXT,
                raw_record JSONB
            )
        )
        INSERT INTO sanctioned_entities (
            snapshot_id, external_id, entity_name, entity_type, program, raw_record
        )
        SELECT $1, external_id, entity_name, entity_type, program, raw_record
        FROM input_rows
        RETURNING id, external_id
        """,
        snapshot_id,
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    mapping = {str(row["external_id"]): int(row["id"]) for row in rows}
    if len(mapping) != len(entities):
        raise OfacImportError(
            f"Entity batch insert returned {len(mapping)} IDs for {len(entities)} entities"
        )
    return mapping


async def _insert_address_batch(
    connection: Any,
    address_rows: Sequence[dict[str, Any]],
) -> int:
    if not address_rows:
        return 0
    rows = await connection.fetch(
        """
        WITH input_rows AS (
            SELECT *
            FROM jsonb_to_recordset($1::jsonb) AS item(
                entity_id BIGINT,
                chain_id BIGINT,
                address TEXT,
                normalized_address TEXT,
                source_entry_id TEXT
            )
        )
        INSERT INTO sanctioned_wallet_addresses (
            entity_id, chain_id, address, normalized_address, source_entry_id
        )
        SELECT entity_id, chain_id, address, normalized_address, source_entry_id
        FROM input_rows
        RETURNING id
        """,
        json.dumps(address_rows, ensure_ascii=False, separators=(",", ":")),
    )
    if len(rows) != len(address_rows):
        raise OfacImportError(
            f"Address batch insert returned {len(rows)} rows for {len(address_rows)} identifiers"
        )
    return len(rows)


async def stage_ofac_sdn_snapshot(
    pool: Any,
    xml_path: str | Path,
    *,
    expected_sha256: str | None = None,
    batch_size: int = _DEFAULT_BATCH_SIZE,
) -> OfacImportReport:
    """Create or retry a STAGED snapshot and atomically insert all SDN entities.

    Existing ACTIVE snapshots are returned unchanged. SUPERSEDED snapshots are
    not silently rebuilt; an operator must make an explicit activation decision.
    A FAILED or STAGED snapshot of the same publication/hash can be safely
    retried because its previous entity rows are deleted and replaced inside
    one transaction.
    """
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
        raise OfacImportError("batch_size must be a positive integer")
    if batch_size > 5000:
        raise OfacImportError("batch_size cannot exceed 5000")

    digest = calculate_sha256(xml_path)
    _validate_expected_sha256(digest, expected_sha256)
    parser = OfacSdnXmlParser(xml_path)
    metadata = parser.read_metadata()
    source_version = f"{metadata.publish_date.isoformat()}-{digest}"

    async with pool.acquire() as connection:
        # Commit the source/snapshot headers separately so an import failure can
        # be represented as FAILED while all data rows remain atomic.
        async with connection.transaction():
            await connection.execute(
                """
                INSERT INTO sanctions_sources (
                    source_code, display_name, jurisdiction, official_url, is_official
                )
                VALUES ($1, $2, $3, $4, TRUE)
                ON CONFLICT (source_code) DO NOTHING
                """,
                OFAC_SOURCE_CODE,
                OFAC_SOURCE_NAME,
                OFAC_JURISDICTION,
                OFAC_OFFICIAL_URL,
            )
            source = await connection.fetchrow(
                """
                SELECT id, is_official, is_enabled, jurisdiction, official_url
                FROM sanctions_sources
                WHERE source_code = $1
                FOR UPDATE
                """,
                OFAC_SOURCE_CODE,
            )
            if source is None:
                raise OfacImportError("Could not create or retrieve the OFAC source")
            if not source["is_official"]:
                raise OfacImportError("Existing OFAC source is not marked official")
            if not source["is_enabled"]:
                raise OfacImportError("OFAC source is disabled; refusing to import")
            if source["jurisdiction"] != OFAC_JURISDICTION:
                raise OfacImportError("Existing OFAC source has an unexpected jurisdiction")
            if source["official_url"] != OFAC_OFFICIAL_URL:
                raise OfacImportError("Existing OFAC source has an unexpected official URL")
            source_id = int(source["id"])

            chain = await connection.fetchrow(
                """
                SELECT chain_id, network_family, is_enabled
                FROM supported_chains
                WHERE chain_id = $1
                """,
                ETHEREUM_MAINNET_CHAIN_ID,
            )
            if chain is None or not chain["is_enabled"] or chain["network_family"] != "EVM":
                raise OfacImportError("Ethereum Mainnet is missing, disabled, or not an EVM chain")

            await connection.execute(
                """
                INSERT INTO sanctions_snapshots (
                    source_id, source_version, sha256, record_count, status
                )
                VALUES ($1, $2, $3, $4, 'STAGED')
                ON CONFLICT (source_id, source_version) DO NOTHING
                """,
                source_id,
                source_version,
                digest,
                metadata.record_count,
            )
            snapshot = await connection.fetchrow(
                """
                SELECT id, status, record_count, wallet_address_count
                FROM sanctions_snapshots
                WHERE source_id = $1 AND source_version = $2
                FOR UPDATE
                """,
                source_id,
                source_version,
            )
            if snapshot is None:
                raise OfacImportError("Could not create or retrieve the OFAC snapshot")
            snapshot_id = int(snapshot["id"])
            snapshot_status = str(snapshot["status"])

        if snapshot_status == "ACTIVE":
            entity_count = await _fetch_count(
                connection,
                "SELECT COUNT(*) FROM sanctioned_entities WHERE snapshot_id = $1",
                snapshot_id,
            )
            address_count = await _fetch_count(
                connection,
                """
                SELECT COUNT(*)
                FROM sanctioned_wallet_addresses AS wa
                JOIN sanctioned_entities AS ent ON ent.id = wa.entity_id
                WHERE ent.snapshot_id = $1 AND wa.chain_id = $2
                """,
                snapshot_id,
                ETHEREUM_MAINNET_CHAIN_ID,
            )
            eth_entity_count = await _fetch_count(
                connection,
                """
                SELECT COUNT(DISTINCT ent.id)
                FROM sanctioned_entities AS ent
                JOIN sanctioned_wallet_addresses AS wa ON wa.entity_id = ent.id
                WHERE ent.snapshot_id = $1 AND wa.chain_id = $2
                """,
                snapshot_id,
                ETHEREUM_MAINNET_CHAIN_ID,
            )
            shared_address_count = await _fetch_count(
                connection,
                """
                SELECT COUNT(*)
                FROM (
                    SELECT wa.normalized_address
                    FROM sanctioned_wallet_addresses AS wa
                    JOIN sanctioned_entities AS ent ON ent.id = wa.entity_id
                    WHERE ent.snapshot_id = $1 AND wa.chain_id = $2
                    GROUP BY wa.normalized_address
                    HAVING COUNT(DISTINCT ent.id) > 1
                ) AS shared_addresses
                """,
                snapshot_id,
                ETHEREUM_MAINNET_CHAIN_ID,
            )
            if entity_count != metadata.record_count:
                raise OfacImportError(
                    "Existing ACTIVE snapshot entity count does not match the XML Record_Count"
                )
            expected_address_count = int(snapshot["wallet_address_count"])
            if address_count != expected_address_count:
                raise OfacImportError(
                    "Existing ACTIVE snapshot ETH address count does not match "
                    "its stored wallet_address_count"
                )
            return OfacImportReport(
                source_id=source_id,
                snapshot_id=snapshot_id,
                source_code=OFAC_SOURCE_CODE,
                source_version=source_version,
                snapshot_status="ACTIVE",
                publish_date=metadata.publish_date.isoformat(),
                sha256=digest,
                record_count=metadata.record_count,
                entity_count=entity_count,
                eth_identifier_count=address_count,
                entities_with_eth_addresses=eth_entity_count,
                shared_eth_address_count=shared_address_count,
                already_existed=True,
            )
        if snapshot_status == "SUPERSEDED":
            raise OfacImportError(
                "This exact OFAC snapshot is already SUPERSEDED; refusing to restage it automatically"
            )

        try:
            async with connection.transaction():
                locked_snapshot = await connection.fetchrow(
                    "SELECT id, status FROM sanctions_snapshots WHERE id = $1 FOR UPDATE",
                    snapshot_id,
                )
                if locked_snapshot is None:
                    raise OfacImportError("OFAC snapshot disappeared before staging")
                locked_status = str(locked_snapshot["status"])
                if locked_status == "ACTIVE":
                    raise OfacImportError("OFAC snapshot became ACTIVE before staging could begin")
                if locked_status == "SUPERSEDED":
                    raise OfacImportError("OFAC snapshot became SUPERSEDED before staging could begin")
                if locked_status == "FAILED":
                    await connection.execute(
                        "UPDATE sanctions_snapshots SET status = 'STAGED' WHERE id = $1",
                        snapshot_id,
                    )

                await connection.execute(
                    "DELETE FROM sanctioned_entities WHERE snapshot_id = $1",
                    snapshot_id,
                )

                entity_batch: list[OfacSdnEntity] = []
                inserted_entities = 0
                inserted_addresses = 0
                inserted_entity_with_eth = 0

                async def flush_batch() -> None:
                    nonlocal inserted_entities, inserted_addresses, inserted_entity_with_eth
                    if not entity_batch:
                        return
                    entity_ids = await _insert_entity_batch(
                        connection, snapshot_id, entity_batch
                    )
                    address_payload: list[dict[str, Any]] = []
                    for entity in entity_batch:
                        seen_addresses: set[str] = set()
                        if entity.eth_addresses:
                            inserted_entity_with_eth += 1
                        for identifier in entity.eth_addresses:
                            normalized = identifier.normalized_address
                            if normalized in seen_addresses:
                                raise OfacImportError(
                                    "Duplicate ETH address within entity "
                                    f"{entity.external_id}; database constraint cannot preserve it"
                                )
                            seen_addresses.add(normalized)
                            address_payload.append(
                                {
                                    "entity_id": entity_ids[entity.external_id],
                                    "chain_id": identifier.chain_id,
                                    "address": identifier.address,
                                    "normalized_address": normalized,
                                    "source_entry_id": identifier.identifier_uid,
                                }
                            )
                    inserted_addresses += await _insert_address_batch(
                        connection, address_payload
                    )
                    inserted_entities += len(entity_batch)
                    entity_batch.clear()

                for entity in parser.iter_entities():
                    entity_batch.append(entity)
                    if len(entity_batch) >= batch_size:
                        await flush_batch()
                await flush_batch()

                stats = parser.stats
                if stats is None or not stats.finalized:
                    raise OfacImportError("OFAC parser did not finalize Record_Count validation")
                if stats.duplicate_eth_addresses_within_entity:
                    raise OfacImportError(
                        "The XML contains duplicate ETH identifiers within an entity"
                    )
                if inserted_entities != metadata.record_count:
                    raise OfacImportError(
                        f"Inserted {inserted_entities} entities; expected {metadata.record_count}"
                    )
                if inserted_addresses != stats.eth_identifier_count:
                    raise OfacImportError(
                        f"Inserted {inserted_addresses} ETH addresses; "
                        f"parser extracted {stats.eth_identifier_count}"
                    )

                db_entity_count = await _fetch_count(
                    connection,
                    "SELECT COUNT(*) FROM sanctioned_entities WHERE snapshot_id = $1",
                    snapshot_id,
                )
                db_address_count = await _fetch_count(
                    connection,
                    """
                    SELECT COUNT(*)
                    FROM sanctioned_wallet_addresses AS wa
                    JOIN sanctioned_entities AS ent ON ent.id = wa.entity_id
                    WHERE ent.snapshot_id = $1 AND wa.chain_id = $2
                    """,
                    snapshot_id,
                    ETHEREUM_MAINNET_CHAIN_ID,
                )
                if db_entity_count != metadata.record_count:
                    raise OfacImportError(
                        f"Database entity count {db_entity_count} != Record_Count {metadata.record_count}"
                    )
                if db_address_count != stats.eth_identifier_count:
                    raise OfacImportError(
                        f"Database ETH address count {db_address_count} != parser count "
                        f"{stats.eth_identifier_count}"
                    )

                await connection.execute(
                    """
                    UPDATE sanctions_snapshots
                    SET wallet_address_count = $2
                    WHERE id = $1 AND status = 'STAGED'
                    """,
                    snapshot_id,
                    db_address_count,
                )

                return OfacImportReport(
                    source_id=source_id,
                    snapshot_id=snapshot_id,
                    source_code=OFAC_SOURCE_CODE,
                    source_version=source_version,
                    snapshot_status="STAGED",
                    publish_date=metadata.publish_date.isoformat(),
                    sha256=digest,
                    record_count=metadata.record_count,
                    entity_count=inserted_entities,
                    eth_identifier_count=inserted_addresses,
                    entities_with_eth_addresses=inserted_entity_with_eth,
                    shared_eth_address_count=stats.shared_eth_address_count,
                )
        except Exception as exc:
            # The data transaction has rolled back. Mark only the snapshot
            # header FAILED, preserving the original exception if this update
            # also fails.
            try:
                async with connection.transaction():
                    await connection.execute(
                        """
                        UPDATE sanctions_snapshots
                        SET status = 'FAILED'
                        WHERE id = $1 AND status = 'STAGED'
                        """,
                        snapshot_id,
                    )
            except Exception as mark_error:  # noqa: BLE001
                exc.add_note(f"Additionally failed to mark OFAC snapshot FAILED: {mark_error}")
            raise


async def activate_ofac_sdn_snapshot(pool: Any, snapshot_id: int) -> OfacActivationReport:
    """Atomically activate a validated STAGED snapshot and supersede its predecessor."""
    if isinstance(snapshot_id, bool) or not isinstance(snapshot_id, int) or snapshot_id < 1:
        raise OfacImportError("snapshot_id must be a positive integer")

    async with pool.acquire() as connection:
        async with connection.transaction():
            snapshot_hint = await connection.fetchrow(
                "SELECT id, source_id FROM sanctions_snapshots WHERE id = $1",
                snapshot_id,
            )
            if snapshot_hint is None:
                raise OfacImportError(f"OFAC snapshot {snapshot_id} does not exist")
            source_id = int(snapshot_hint["source_id"])

            # Lock order is always source first, snapshot second, serializing
            # activation attempts for the same source.
            source = await connection.fetchrow(
                """
                SELECT id, is_official, is_enabled, jurisdiction, official_url
                FROM sanctions_sources
                WHERE id = $1
                FOR UPDATE
                """,
                source_id,
            )
            if (
                source is None
                or not source["is_official"]
                or not source["is_enabled"]
                or source["jurisdiction"] != OFAC_JURISDICTION
                or source["official_url"] != OFAC_OFFICIAL_URL
            ):
                raise OfacImportError("OFAC source is missing, disabled, or not correctly configured")

            snapshot = await connection.fetchrow(
                """
                SELECT
                    id,
                    source_id,
                    source_version,
                    status,
                    record_count,
                    wallet_address_count,
                    effective_at
                FROM sanctions_snapshots
                WHERE id = $1
                FOR UPDATE
                """,
                snapshot_id,
            )
            if snapshot is None or int(snapshot["source_id"]) != source_id:
                raise OfacImportError("OFAC snapshot is unavailable or has an invalid source")
            status = str(snapshot["status"])
            if status == "ACTIVE":
                entity_count = await _fetch_count(
                    connection,
                    "SELECT COUNT(*) FROM sanctioned_entities WHERE snapshot_id = $1",
                    snapshot_id,
                )
                address_count = await _fetch_count(
                    connection,
                    """
                    SELECT COUNT(*) FROM sanctioned_wallet_addresses wa
                    JOIN sanctioned_entities ent ON ent.id = wa.entity_id
                    WHERE ent.snapshot_id = $1 AND wa.chain_id = $2
                    """,
                    snapshot_id,
                    ETHEREUM_MAINNET_CHAIN_ID,
                )
                expected_entity_count = int(snapshot["record_count"])
                expected_address_count = int(snapshot["wallet_address_count"])
                if entity_count != expected_entity_count:
                    raise OfacImportError(
                        "Existing ACTIVE snapshot entity count does not match its stored record_count"
                    )
                if address_count != expected_address_count:
                    raise OfacImportError(
                        "Existing ACTIVE snapshot ETH address count does not match "
                        "its stored wallet_address_count"
                    )
                return OfacActivationReport(
                    source_id=source_id,
                    snapshot_id=snapshot_id,
                    previous_active_snapshot_id=None,
                    snapshot_status="ACTIVE",
                    record_count=entity_count,
                    eth_address_count=address_count,
                )
            if status != "STAGED":
                raise OfacImportError(
                    f"Only STAGED snapshots can be activated; current status is {status}"
                )

            expected_count = int(snapshot["record_count"])
            entity_count = await _fetch_count(
                connection,
                "SELECT COUNT(*) FROM sanctioned_entities WHERE snapshot_id = $1",
                snapshot_id,
            )
            address_count = await _fetch_count(
                connection,
                """
                SELECT COUNT(*) FROM sanctioned_wallet_addresses wa
                JOIN sanctioned_entities ent ON ent.id = wa.entity_id
                WHERE ent.snapshot_id = $1 AND wa.chain_id = $2
                """,
                snapshot_id,
                ETHEREUM_MAINNET_CHAIN_ID,
            )
            if entity_count != expected_count:
                raise OfacImportError(
                    f"Cannot activate incomplete snapshot: {entity_count} entities; "
                    f"expected {expected_count}"
                )
            expected_address_count = int(snapshot["wallet_address_count"])
            if address_count != expected_address_count:
                raise OfacImportError(
                    "Cannot activate snapshot: ETH address count "
                    f"{address_count} does not match stored wallet_address_count "
                    f"{expected_address_count}"
                )
            previous = await connection.fetchrow(
                """
                SELECT id FROM sanctions_snapshots
                WHERE source_id = $1 AND status = 'ACTIVE'
                ORDER BY imported_at DESC
                LIMIT 1
                FOR UPDATE
                """,
                source_id,
            )
            previous_id = int(previous["id"]) if previous is not None else None
            await connection.execute(
                """
                UPDATE sanctions_snapshots
                SET status = 'SUPERSEDED'
                WHERE source_id = $1 AND status = 'ACTIVE' AND id <> $2
                """,
                source_id,
                snapshot_id,
            )
            try:
                publication_date = date.fromisoformat(str(snapshot["source_version"])[:10])
            except ValueError as exc:
                raise OfacImportError("Snapshot source_version has no valid publication date") from exc
            effective_at = snapshot["effective_at"] or datetime.combine(
                publication_date,
                time.min,
                tzinfo=UTC,
            )
            await connection.execute(
                """
                UPDATE sanctions_snapshots
                SET status = 'ACTIVE', effective_at = COALESCE(effective_at, $2)
                WHERE id = $1 AND status = 'STAGED'
                """,
                snapshot_id,
                effective_at,
            )
            return OfacActivationReport(
                source_id=source_id,
                snapshot_id=snapshot_id,
                previous_active_snapshot_id=previous_id,
                snapshot_status="ACTIVE",
                record_count=entity_count,
                eth_address_count=address_count,
            )
