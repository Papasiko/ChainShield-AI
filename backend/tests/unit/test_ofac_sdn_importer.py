"""Unit tests for transactional OFAC SDN snapshot importing."""

from __future__ import annotations

import copy
import hashlib
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.ingesters.ofac_sdn_importer import (
    OFAC_SOURCE_CODE,
    OfacImportError,
    activate_ofac_sdn_snapshot,
    inspect_ofac_sdn_file,
    stage_ofac_sdn_snapshot,
)
from app.ingesters.ofac_sdn_parser import OFAC_SDN_NAMESPACE, OfacXmlParseError


def _entity(
    uid: str,
    name: str,
    *,
    kind: str = "Individual",
    identifiers: str = "",
) -> str:
    first, _, last = name.partition(" ")
    return f"""<sdnEntry>
      <uid>{uid}</uid><firstName>{first}</firstName><lastName>{last}</lastName>
      <sdnType>{kind}</sdnType><programList><program>TEST</program></programList>
      {f'<idList>{identifiers}</idList>' if identifiers else ''}
    </sdnEntry>"""


def _eth(uid: str, address: str) -> str:
    return f"""<id><uid>{uid}</uid><idType>Digital Currency Address - ETH</idType>
      <idNumber>{address}</idNumber></id>"""


def _write_xml(path: Path, entries: str, count: int | None = None) -> Path:
    if count is None:
        count = entries.count("<sdnEntry>")
    path.write_text(
        f'''<?xml version="1.0" encoding="UTF-8"?>
<sdnList xmlns="{OFAC_SDN_NAMESPACE}">
  <publshInformation><Publish_Date>12/18/2026</Publish_Date>
  <Record_Count>{count}</Record_Count></publshInformation>
  {entries}
</sdnList>''',
        encoding="utf-8",
    )
    return path


class FakeTransaction:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection
        self.before: dict[str, Any] | None = None

    async def __aenter__(self) -> None:
        self.before = copy.deepcopy(self.connection.state)

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is not None and self.before is not None:
            self.connection.state = self.before
        return False


class FakeConnection:
    def __init__(self) -> None:
        self.state: dict[str, Any] = {
            "sources": {},
            "snapshots": {},
            "entities": {},
            "addresses": [],
            "next_source_id": 1,
            "next_snapshot_id": 1,
            "next_entity_id": 1,
            "next_address_id": 1,
            "chain": {"chain_id": 1, "network_family": "EVM", "is_enabled": True},
        }

    def transaction(self) -> FakeTransaction:
        return FakeTransaction(self)

    async def execute(self, query: str, *args: Any) -> str:
        sql = " ".join(query.lower().split())
        if sql.startswith("insert into sanctions_sources"):
            code, display, jurisdiction, official_url = args
            self.state["sources"].setdefault(
                code,
                {
                    "id": self.state["next_source_id"],
                    "source_code": code,
                    "display_name": display,
                    "jurisdiction": jurisdiction,
                    "official_url": official_url,
                    "is_official": True,
                    "is_enabled": True,
                },
            )
            self.state["next_source_id"] = max(
                self.state["next_source_id"], self.state["sources"][code]["id"] + 1
            )
            return "INSERT 0 1"
        if sql.startswith("insert into sanctions_snapshots"):
            source_id, source_version, sha256, record_count = args
            key = (source_id, source_version)
            if key not in self.state["snapshots"]:
                snapshot_id = self.state["next_snapshot_id"]
                self.state["next_snapshot_id"] += 1
                self.state["snapshots"][key] = {
                    "id": snapshot_id,
                    "source_id": source_id,
                    "source_version": source_version,
                    "sha256": sha256,
                    "record_count": record_count,
                    "wallet_address_count": 0,
                    "status": "STAGED",
                    "effective_at": None,
                }
            return "INSERT 0 1"
        if sql.startswith("update sanctions_snapshots set wallet_address_count"):
            snapshot_id, address_count = args
            for row in self.state["snapshots"].values():
                if row["id"] == snapshot_id:
                    row["wallet_address_count"] = address_count
            return "UPDATE 1"
        if sql.startswith("delete from sanctioned_entities"):
            snapshot_id = args[0]
            entity_ids = {
                entity_id
                for entity_id, row in self.state["entities"].items()
                if row["snapshot_id"] == snapshot_id
            }
            for entity_id in entity_ids:
                del self.state["entities"][entity_id]
            self.state["addresses"] = [
                row for row in self.state["addresses"] if row["entity_id"] not in entity_ids
            ]
            return "DELETE"
        if sql.startswith("update sanctions_snapshots set status = 'staged'"):
            snapshot_id = args[0]
            for row in self.state["snapshots"].values():
                if row["id"] == snapshot_id:
                    row["status"] = "STAGED"
            return "UPDATE 1"
        if sql.startswith("update sanctions_snapshots set status = 'failed'"):
            snapshot_id = args[0]
            for row in self.state["snapshots"].values():
                if row["id"] == snapshot_id and row["status"] == "STAGED":
                    row["status"] = "FAILED"
            return "UPDATE 1"
        if sql.startswith("update sanctions_snapshots set status = 'superseded'"):
            source_id, target_id = args
            for row in self.state["snapshots"].values():
                if row["source_id"] == source_id and row["status"] == "ACTIVE" and row["id"] != target_id:
                    row["status"] = "SUPERSEDED"
            return "UPDATE 1"
        if sql.startswith("update sanctions_snapshots set status = 'active'"):
            snapshot_id, effective_at = args
            for row in self.state["snapshots"].values():
                if row["id"] == snapshot_id and row["status"] == "STAGED":
                    row["status"] = "ACTIVE"
                    row["effective_at"] = row["effective_at"] or effective_at
            return "UPDATE 1"
        raise AssertionError(f"Unexpected execute SQL: {sql}")

    async def fetchrow(self, query: str, *args: Any) -> dict[str, Any] | None:
        sql = " ".join(query.lower().split())
        if "from sanctions_sources" in sql and "where source_code" in sql:
            return self.state["sources"].get(args[0])
        if "from sanctions_sources" in sql and "where id" in sql:
            return next((row for row in self.state["sources"].values() if row["id"] == args[0]), None)
        if "from supported_chains" in sql:
            return self.state["chain"]
        if "from sanctions_snapshots" in sql and "where source_id = $1 and source_version" in sql:
            return self.state["snapshots"].get((args[0], args[1]))
        if "from sanctions_snapshots" in sql and "where id = $1" in sql:
            snapshot_id = args[0]
            return next((row for row in self.state["snapshots"].values() if row["id"] == snapshot_id), None)
        if "from sanctions_snapshots" in sql and "where source_id = $1 and status = 'active'" in sql:
            source_id = args[0]
            active = [
                row for row in self.state["snapshots"].values()
                if row["source_id"] == source_id and row["status"] == "ACTIVE"
            ]
            return active[0] if active else None
        raise AssertionError(f"Unexpected fetchrow SQL: {sql}")

    async def fetch(self, query: str, *args: Any) -> list[dict[str, Any]]:
        sql = " ".join(query.lower().split())
        if "insert into sanctioned_entities" in sql:
            snapshot_id, raw_payload = args
            payload = json.loads(raw_payload)
            result = []
            for item in payload:
                entity_id = self.state["next_entity_id"]
                self.state["next_entity_id"] += 1
                self.state["entities"][entity_id] = {
                    "id": entity_id,
                    "snapshot_id": snapshot_id,
                    **item,
                }
                result.append({"id": entity_id, "external_id": item["external_id"]})
            return result
        if "insert into sanctioned_wallet_addresses" in sql:
            (raw_payload,) = args
            payload = json.loads(raw_payload)
            result = []
            existing = {
                (row["entity_id"], row["chain_id"], row["normalized_address"])
                for row in self.state["addresses"]
            }
            for item in payload:
                key = (item["entity_id"], item["chain_id"], item["normalized_address"])
                if key in existing:
                    raise RuntimeError("unique constraint violation")
                existing.add(key)
                address_id = self.state["next_address_id"]
                self.state["next_address_id"] += 1
                self.state["addresses"].append({"id": address_id, **item})
                result.append({"id": address_id})
            return result
        raise AssertionError(f"Unexpected fetch SQL: {sql}")

    async def fetchval(self, query: str, *args: Any) -> int:
        sql = " ".join(query.lower().split())
        if "group by wa.normalized_address" in sql:
            snapshot_id, chain_id = args
            entity_ids = {
                entity_id for entity_id, row in self.state["entities"].items()
                if row["snapshot_id"] == snapshot_id
            }
            grouped: dict[str, set[int]] = {}
            for row in self.state["addresses"]:
                if row["entity_id"] in entity_ids and row["chain_id"] == chain_id:
                    grouped.setdefault(row["normalized_address"], set()).add(row["entity_id"])
            return sum(1 for linked_entities in grouped.values() if len(linked_entities) > 1)
        if "count(*)" in sql and "from sanctioned_entities" in sql and "join" not in sql:
            snapshot_id = args[0]
            return sum(1 for row in self.state["entities"].values() if row["snapshot_id"] == snapshot_id)
        if "count(*)" in sql and "from sanctioned_wallet_addresses" in sql:
            snapshot_id, chain_id = args
            entity_ids = {
                entity_id for entity_id, row in self.state["entities"].items()
                if row["snapshot_id"] == snapshot_id
            }
            return sum(
                1 for row in self.state["addresses"]
                if row["entity_id"] in entity_ids and row["chain_id"] == chain_id
            )
        if "count(distinct ent.id)" in sql:
            snapshot_id, chain_id = args
            entity_ids = {
                entity_id for entity_id, row in self.state["entities"].items()
                if row["snapshot_id"] == snapshot_id
            }
            return len({
                row["entity_id"] for row in self.state["addresses"]
                if row["entity_id"] in entity_ids and row["chain_id"] == chain_id
            })
        raise AssertionError(f"Unexpected fetchval SQL: {sql}")


class FakePool:
    def __init__(self) -> None:
        self.connection = FakeConnection()

    @asynccontextmanager
    async def acquire(self):
        yield self.connection


def _one_entity_xml(path: Path) -> Path:
    address = "0x252a8bd2319d8a555b872990601221b3a2053bce"
    entry = _entity("100", "Ada Lovelace", identifiers=_eth("200", address))
    return _write_xml(path, entry)


def test_inspect_validates_xml_and_hash_without_database_writes(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    digest = hashlib.sha256(xml_path.read_bytes()).hexdigest()

    report = inspect_ofac_sdn_file(xml_path, expected_sha256=digest)

    assert report.dry_run is True
    assert report.snapshot_status == "VALIDATED"
    assert report.record_count == 1
    assert report.eth_identifier_count == 1
    assert report.sha256 == digest


def test_inspect_rejects_expected_hash_mismatch(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    with pytest.raises(OfacImportError, match="does not match"):
        inspect_ofac_sdn_file(xml_path, expected_sha256="0" * 64)


def test_stage_imports_entity_and_eth_identifier_with_both_source_uids(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    report = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path, batch_size=1))

    assert report.snapshot_status == "STAGED"
    assert report.record_count == 1
    assert report.entity_count == 1
    assert report.eth_identifier_count == 1
    assert len(pool.connection.state["entities"]) == 1
    address = pool.connection.state["addresses"][0]
    entity = next(iter(pool.connection.state["entities"].values()))
    assert entity["external_id"] == "100"
    assert address["source_entry_id"] == "200"
    assert address["entity_id"] == entity["id"]
    assert address["chain_id"] == 1
    snapshot = next(iter(pool.connection.state["snapshots"].values()))
    assert snapshot["wallet_address_count"] == 1


def test_stage_preserves_shared_address_as_two_entity_relationships(tmp_path: Path) -> None:
    address = "0x761edd1234567890123456789012345678903510"
    entries = (
        _entity("100", "Ilya BOYKOV", identifiers=_eth("200", address))
        + _entity("101", "Vitold OBERTAS", identifiers=_eth("201", address))
    )
    xml_path = _write_xml(tmp_path / "SDN.XML", entries)
    pool = FakePool()

    import asyncio
    report = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))

    assert report.record_count == 2
    assert report.eth_identifier_count == 2
    assert len(pool.connection.state["addresses"]) == 2
    assert len({row["normalized_address"] for row in pool.connection.state["addresses"]}) == 1
    assert len({row["entity_id"] for row in pool.connection.state["addresses"]}) == 2


def test_failed_record_count_validation_rolls_back_rows_and_marks_snapshot_failed(tmp_path: Path) -> None:
    entry = _entity("100", "Ada Lovelace")
    xml_path = _write_xml(tmp_path / "SDN.XML", entry, count=2)
    pool = FakePool()

    import asyncio
    with pytest.raises(OfacXmlParseError, match="Record_Count mismatch"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))

    snapshot = next(iter(pool.connection.state["snapshots"].values()))
    assert snapshot["status"] == "FAILED"
    assert pool.connection.state["entities"] == {}
    assert pool.connection.state["addresses"] == []


def test_stage_rejects_duplicate_eth_address_inside_one_entity(tmp_path: Path) -> None:
    address = "0x252a8bd2319d8a555b872990601221b3a2053bce"
    identifiers = _eth("200", address) + _eth("201", address)
    xml_path = _write_xml(
        tmp_path / "SDN.XML",
        _entity("100", "Ada Lovelace", identifiers=identifiers),
    )
    pool = FakePool()

    import asyncio
    with pytest.raises(OfacImportError, match="Duplicate ETH"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))

    snapshot = next(iter(pool.connection.state["snapshots"].values()))
    assert snapshot["status"] == "FAILED"
    assert pool.connection.state["entities"] == {}


def test_activate_changes_staged_to_active_and_sets_publication_date(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    activated = asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))

    snapshot = next(iter(pool.connection.state["snapshots"].values()))
    assert activated.snapshot_status == "ACTIVE"
    assert snapshot["status"] == "ACTIVE"
    assert snapshot["effective_at"] == datetime(2026, 12, 18, tzinfo=UTC)


def test_activation_is_idempotent_for_already_active_snapshot(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))
    again = asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))

    assert again.snapshot_status == "ACTIVE"
    assert len(pool.connection.state["entities"]) == 1
    assert len(pool.connection.state["addresses"]) == 1


def test_activation_supersedes_previous_active_snapshot(tmp_path: Path) -> None:
    path_one = _write_xml(tmp_path / "one.xml", _entity("100", "Ada Lovelace"))
    path_two = _write_xml(tmp_path / "two.xml", _entity("100", "Ada Byron"))
    pool = FakePool()

    import asyncio
    first = asyncio.run(stage_ofac_sdn_snapshot(pool, path_one))
    asyncio.run(activate_ofac_sdn_snapshot(pool, first.snapshot_id or 0))
    second = asyncio.run(stage_ofac_sdn_snapshot(pool, path_two))
    result = asyncio.run(activate_ofac_sdn_snapshot(pool, second.snapshot_id or 0))

    statuses = {row["id"]: row["status"] for row in pool.connection.state["snapshots"].values()}
    assert statuses[first.snapshot_id] == "SUPERSEDED"
    assert statuses[second.snapshot_id] == "ACTIVE"
    assert result.previous_active_snapshot_id == first.snapshot_id


def test_restage_is_idempotent_for_existing_staged_snapshot(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    first = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    second = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))

    assert first.snapshot_id == second.snapshot_id
    assert second.snapshot_status == "STAGED"
    assert len(pool.connection.state["entities"]) == 1
    assert len(pool.connection.state["addresses"]) == 1


def test_restage_rejects_superseded_snapshot(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))
    # Mark it superseded as if a newer publication had been activated.
    next(iter(pool.connection.state["snapshots"].values()))["status"] = "SUPERSEDED"

    with pytest.raises(OfacImportError, match="SUPERSEDED"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))


def test_disabled_source_prevents_staging(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()
    pool.connection.state["sources"][OFAC_SOURCE_CODE] = {
        "id": 1,
        "source_code": OFAC_SOURCE_CODE,
        "is_official": True,
        "is_enabled": False,
    }

    import asyncio
    with pytest.raises(OfacImportError, match="disabled"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))


def test_non_official_source_prevents_staging(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()
    pool.connection.state["sources"][OFAC_SOURCE_CODE] = {
        "id": 1,
        "source_code": OFAC_SOURCE_CODE,
        "is_official": False,
        "is_enabled": True,
    }

    import asyncio
    with pytest.raises(OfacImportError, match="not marked official"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))


def test_disabled_ethereum_chain_prevents_staging(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()
    pool.connection.state["chain"]["is_enabled"] = False

    import asyncio
    with pytest.raises(OfacImportError, match="Ethereum Mainnet"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))


def test_invalid_batch_size_is_rejected(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    with pytest.raises(OfacImportError, match="batch_size"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path, batch_size=0))


def test_activation_rejects_incomplete_snapshot(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio
    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    pool.connection.state["entities"].clear()

    with pytest.raises(OfacImportError, match="incomplete snapshot"):
        asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))

    snapshot = next(iter(pool.connection.state["snapshots"].values()))
    assert snapshot["status"] == "STAGED"


def test_already_active_snapshot_reports_shared_address_count(tmp_path: Path) -> None:
    address = "0x761edd1234567890123456789012345678903510"
    entries = (
        _entity("100", "Ilya BOYKOV", identifiers=_eth("200", address))
        + _entity("101", "Vitold OBERTAS", identifiers=_eth("201", address))
    )
    xml_path = _write_xml(tmp_path / "SDN.XML", entries)
    pool = FakePool()

    import asyncio
    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))
    existing = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))

    assert existing.already_existed is True
    assert existing.snapshot_status == "ACTIVE"
    assert existing.shared_eth_address_count == 1
    assert existing.entities_with_eth_addresses == 2

def test_activation_rejects_mismatched_wallet_address_count(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio

    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    pool.connection.state["addresses"].clear()

    with pytest.raises(OfacImportError, match="wallet_address_count"):
        asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))

    snapshot = next(iter(pool.connection.state["snapshots"].values()))
    assert snapshot["status"] == "STAGED"


def test_active_activation_rejects_mismatched_wallet_address_count(tmp_path: Path) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio

    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))
    pool.connection.state["addresses"].clear()

    with pytest.raises(OfacImportError, match="stored wallet_address_count"):
        asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))


def test_restage_of_active_snapshot_rejects_mismatched_wallet_address_count(
    tmp_path: Path,
) -> None:
    xml_path = _one_entity_xml(tmp_path / "SDN.XML")
    pool = FakePool()

    import asyncio

    staged = asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
    asyncio.run(activate_ofac_sdn_snapshot(pool, staged.snapshot_id or 0))
    pool.connection.state["addresses"].clear()

    with pytest.raises(OfacImportError, match="stored wallet_address_count"):
        asyncio.run(stage_ofac_sdn_snapshot(pool, xml_path))
