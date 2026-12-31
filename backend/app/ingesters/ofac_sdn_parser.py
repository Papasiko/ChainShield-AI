"""Streaming parser for the official legacy OFAC SDN.XML publication.

The parser intentionally extracts every SDN entry but only creates wallet
identifier records for the exact identifier type ``Digital Currency Address - ETH``.
It does not perform database writes.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import cast

OFAC_SDN_NAMESPACE = (
    "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/XML"
)
OFAC_SDN_ROOT = "sdnList"
OFAC_ETH_IDENTIFIER_TYPE = "Digital Currency Address - ETH"
ETHEREUM_MAINNET_CHAIN_ID = 1
SUPPORTED_ENTITY_TYPES = frozenset({"Entity", "Individual", "Vessel", "Aircraft"})
DEFAULT_MAX_XML_BYTES = 67_108_864  # 64 MiB; aligned with the downloader limit.
_ETH_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
_UID_RE = re.compile(r"^[0-9]+$")

type JsonValue = str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]


class OfacXmlParseError(ValueError):
    """Raised when an OFAC SDN.XML document is malformed or inconsistent."""


@dataclass(frozen=True, slots=True)
class OfacPublicationMetadata:
    """Publication metadata declared in the XML's ``publshInformation`` node."""

    publish_date: date
    raw_publish_date: str
    record_count: int
    namespace: str


@dataclass(frozen=True, slots=True)
class OfacEthIdentifier:
    """One official ETH address identifier attached to an SDN entity."""

    identifier_uid: str
    id_type: str
    address: str
    normalized_address: str
    chain_id: int = ETHEREUM_MAINNET_CHAIN_ID


@dataclass(frozen=True, slots=True)
class OfacSdnEntity:
    """A single SDN entity and its Ethereum address identifiers."""

    external_id: str
    entity_name: str
    entity_type: str
    programs: tuple[str, ...]
    program: str | None
    eth_addresses: tuple[OfacEthIdentifier, ...]
    raw_record: dict[str, JsonValue]


@dataclass(slots=True)
class OfacSdnParseStats:
    """Counters populated as ``iter_entities`` is fully consumed."""

    expected_record_count: int
    parsed_record_count: int = 0
    entities_with_eth_addresses: int = 0
    eth_identifier_count: int = 0
    entity_type_counts: Counter[str] = field(default_factory=Counter)
    shared_eth_address_count: int = 0
    duplicate_eth_addresses_within_entity: int = 0
    finalized: bool = False
    _seen_entity_uids: set[str] = field(default_factory=set, repr=False)
    _seen_eth_identifier_uids: set[str] = field(default_factory=set, repr=False)
    _address_entities: dict[str, set[str]] = field(
        default_factory=lambda: defaultdict(set), repr=False
    )


class OfacSdnXmlParser:
    """Read and validate a legacy OFAC SDN.XML file using ``iterparse``.

    Usage::

        parser = OfacSdnXmlParser(path)
        metadata = parser.read_metadata()
        for entity in parser.iter_entities():
            ...  # stage or validate one entity at a time
        assert parser.stats.finalized

    ``read_metadata`` and ``iter_entities`` each make a streaming pass. This
    lets an importer create a staged snapshot using the publication date and
    then insert entries incrementally without loading the XML tree or all
    parsed entities into memory. The iterator validates Record_Count only
    after it has been completely consumed.
    """

    def __init__(
        self,
        xml_path: str | Path,
        *,
        max_xml_bytes: int = DEFAULT_MAX_XML_BYTES,
    ) -> None:
        self.xml_path = Path(xml_path)
        if isinstance(max_xml_bytes, bool) or not isinstance(max_xml_bytes, int):
            raise OfacXmlParseError("max_xml_bytes must be a positive integer")
        if max_xml_bytes <= 0:
            raise OfacXmlParseError("max_xml_bytes must be a positive integer")
        self.max_xml_bytes = max_xml_bytes
        self.metadata: OfacPublicationMetadata | None = None
        self.stats: OfacSdnParseStats | None = None
        self._file_signature: tuple[int, int] | None = None
        self._validate_file()
        self._reject_unsafe_declarations()

    def _validate_file(self) -> None:
        if not self.xml_path.exists() or not self.xml_path.is_file():
            raise OfacXmlParseError(f"XML file does not exist or is not a file: {self.xml_path}")
        try:
            stat = self.xml_path.stat()
        except OSError as exc:
            raise OfacXmlParseError(f"Cannot inspect XML file: {exc}") from exc
        if stat.st_size <= 0:
            raise OfacXmlParseError("XML file is empty")
        if stat.st_size > self.max_xml_bytes:
            raise OfacXmlParseError(
                f"XML file is {stat.st_size} bytes; limit is {self.max_xml_bytes} bytes"
            )
        self._file_signature = (stat.st_size, stat.st_mtime_ns)

    def _reject_unsafe_declarations(self) -> None:
        """Reject DTD/entity declarations before passing input to ElementTree.

        The official legacy feed is UTF-8 XML and does not require a DTD. A
        small overlap is retained so declarations split across read chunks are
        still detected without loading the complete file into memory.
        """
        tail = b""
        try:
            with self.xml_path.open("rb") as source:
                while chunk := source.read(64 * 1024):
                    if b"\x00" in chunk:
                        raise OfacXmlParseError("Only UTF-8-compatible XML input is supported")
                    probe = (tail + chunk).upper()
                    if b"<!DOCTYPE" in probe or b"<!ENTITY" in probe:
                        raise OfacXmlParseError("DTD and entity declarations are not allowed")
                    tail = probe[-16:]
        except OfacXmlParseError:
            raise
        except OSError as exc:
            raise OfacXmlParseError(f"Cannot inspect XML declarations: {exc}") from exc

    def _ensure_unchanged(self) -> None:
        try:
            stat = self.xml_path.stat()
        except OSError as exc:
            raise OfacXmlParseError(f"Cannot access XML file: {exc}") from exc
        signature = (stat.st_size, stat.st_mtime_ns)
        if signature != self._file_signature:
            raise OfacXmlParseError("XML file changed between parser passes")

    def read_metadata(self) -> OfacPublicationMetadata:
        """Read root/namespace and publication metadata without retaining entries."""
        self._ensure_unchanged()
        root_seen = False
        metadata_seen = False
        metadata: OfacPublicationMetadata | None = None
        stack: list[ET.Element] = []

        try:
            with self.xml_path.open("rb") as source:
                for event, elem in ET.iterparse(source, events=("start", "end")):
                    if event == "start":
                        if not root_seen:
                            namespace, local_name = _split_tag(elem.tag)
                            if local_name != OFAC_SDN_ROOT:
                                raise OfacXmlParseError(
                                    f"Unexpected XML root {local_name!r}; expected {OFAC_SDN_ROOT!r}"
                                )
                            if namespace != OFAC_SDN_NAMESPACE:
                                raise OfacXmlParseError(
                                    f"Unexpected OFAC namespace: {namespace!r}"
                                )
                            root_seen = True
                        else:
                            _require_namespace(elem, OFAC_SDN_NAMESPACE)
                        stack.append(elem)
                        continue

                    if len(stack) == 2 and _local_name(elem.tag) == "publshInformation":
                        if metadata_seen:
                            raise OfacXmlParseError("XML contains multiple publshInformation nodes")
                        metadata = _parse_publication_metadata(elem)
                        metadata_seen = True
                        elem.clear()
                        stack[-2].remove(elem)

                    stack.pop()

                    if metadata_seen:
                        break
        except OfacXmlParseError:
            raise
        except (ET.ParseError, OSError) as exc:
            raise OfacXmlParseError(f"Could not read OFAC XML metadata: {exc}") from exc

        if not root_seen:
            raise OfacXmlParseError("XML document has no root element")
        if metadata is None:
            raise OfacXmlParseError("XML is missing publshInformation")

        self.metadata = metadata
        self.stats = OfacSdnParseStats(expected_record_count=metadata.record_count)
        return metadata

    def iter_entities(self) -> Iterator[OfacSdnEntity]:
        """Yield all SDN entries; validate metadata and Record_Count at exhaustion.

        Call ``read_metadata`` first. The caller must consume this iterator fully
        for final Record_Count and duplicate checks to run.
        """
        if self.metadata is None:
            raise OfacXmlParseError("Call read_metadata() before iter_entities()")
        self._ensure_unchanged()

        stats = OfacSdnParseStats(expected_record_count=self.metadata.record_count)
        self.stats = stats
        root_seen = False
        metadata_seen = False
        stack: list[ET.Element] = []

        try:
            with self.xml_path.open("rb") as source:
                for event, elem in ET.iterparse(source, events=("start", "end")):
                    if event == "start":
                        if not root_seen:
                            namespace, local_name = _split_tag(elem.tag)
                            if local_name != OFAC_SDN_ROOT or namespace != OFAC_SDN_NAMESPACE:
                                raise OfacXmlParseError(
                                    "XML root or namespace changed between parser passes"
                                )
                            root_seen = True
                        else:
                            _require_namespace(elem, OFAC_SDN_NAMESPACE)
                        stack.append(elem)
                        continue

                    if len(stack) == 2:
                        top_level_name = _local_name(elem.tag)
                        if top_level_name == "publshInformation":
                            if metadata_seen:
                                raise OfacXmlParseError(
                                    "XML contains multiple publshInformation nodes"
                                )
                            current_metadata = _parse_publication_metadata(elem)
                            if current_metadata != self.metadata:
                                raise OfacXmlParseError(
                                    "Publication metadata changed between parser passes"
                                )
                            metadata_seen = True
                            elem.clear()
                            stack[-2].remove(elem)
                        elif top_level_name == "sdnEntry":
                            entity = _parse_entity(elem)
                            _record_entity_stats(entity, stats)
                            stats.parsed_record_count += 1
                            elem.clear()
                            stack[-2].remove(elem)
                            stack.pop()
                            yield entity
                            continue
                        else:
                            raise OfacXmlParseError(
                                f"Unexpected top-level XML element: {top_level_name!r}"
                            )

                    stack.pop()
        except OfacXmlParseError:
            raise
        except ET.ParseError as exc:
            raise OfacXmlParseError(f"Malformed OFAC XML: {exc}") from exc
        except OSError as exc:
            raise OfacXmlParseError(f"Could not read OFAC XML: {exc}") from exc

        if not root_seen:
            raise OfacXmlParseError("XML document has no root element")
        if not metadata_seen:
            raise OfacXmlParseError("XML is missing publshInformation")
        if stats.parsed_record_count != self.metadata.record_count:
            raise OfacXmlParseError(
                "Record_Count mismatch: "
                f"declared {self.metadata.record_count}, parsed {stats.parsed_record_count}"
            )
        stats.shared_eth_address_count = sum(
            1 for entity_uids in stats._address_entities.values() if len(entity_uids) > 1
        )
        stats.finalized = True

    def inspect(self) -> OfacSdnParseStats:
        """Fully parse and validate the document without retaining entity objects."""
        if self.metadata is None:
            self.read_metadata()
        for _entity in self.iter_entities():
            pass
        assert self.stats is not None
        return self.stats


def _split_tag(tag: str) -> tuple[str | None, str]:
    if tag.startswith("{") and "}" in tag:
        namespace, local_name = tag[1:].split("}", 1)
        return namespace, local_name
    return None, tag


def _local_name(tag: str) -> str:
    return _split_tag(tag)[1]


def _require_namespace(elem: ET.Element, expected: str) -> None:
    namespace, local_name = _split_tag(elem.tag)
    if namespace != expected:
        raise OfacXmlParseError(
            f"Unexpected namespace on {local_name!r}: {namespace!r}"
        )


def _direct_children(parent: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in list(parent) if _local_name(child.tag) == name]


def _one_direct_text(parent: ET.Element, name: str, *, required: bool = False) -> str | None:
    matches = _direct_children(parent, name)
    if len(matches) > 1:
        raise OfacXmlParseError(f"Element contains multiple {name!r} fields")
    if not matches:
        if required:
            raise OfacXmlParseError(f"Element is missing required {name!r}")
        return None
    value = (matches[0].text or "").strip()
    if required and not value:
        raise OfacXmlParseError(f"Required field {name!r} is empty")
    return value or None


def _parse_publication_metadata(elem: ET.Element) -> OfacPublicationMetadata:
    raw_date = _one_direct_text(elem, "Publish_Date", required=True)
    raw_count = _one_direct_text(elem, "Record_Count", required=True)
    assert raw_date is not None and raw_count is not None

    try:
        parsed_date = datetime.strptime(raw_date, "%m/%d/%Y").date()
    except ValueError as exc:
        raise OfacXmlParseError(
            f"Invalid Publish_Date {raw_date!r}; expected MM/DD/YYYY"
        ) from exc

    if not _UID_RE.fullmatch(raw_count):
        raise OfacXmlParseError(f"Invalid Record_Count value: {raw_count!r}")
    record_count = int(raw_count)
    if record_count <= 0:
        raise OfacXmlParseError("Record_Count must be greater than zero")

    namespace, _ = _split_tag(elem.tag)
    if namespace != OFAC_SDN_NAMESPACE:
        raise OfacXmlParseError("publshInformation has an unexpected namespace")

    return OfacPublicationMetadata(
        publish_date=parsed_date,
        raw_publish_date=raw_date,
        record_count=record_count,
        namespace=namespace,
    )


def _parse_entity(elem: ET.Element) -> OfacSdnEntity:
    external_id = _one_direct_text(elem, "uid", required=True)
    first_name = _one_direct_text(elem, "firstName") or ""
    middle_name = _one_direct_text(elem, "middleName") or ""
    last_name = _one_direct_text(elem, "lastName") or ""
    entity_name = " ".join(
        part for part in (first_name, middle_name, last_name) if part
    ).strip()
    entity_type = _one_direct_text(elem, "sdnType", required=True)

    assert external_id is not None and entity_type is not None
    if not _UID_RE.fullmatch(external_id):
        raise OfacXmlParseError(f"Invalid SDN entity UID: {external_id!r}")
    if not entity_name:
        raise OfacXmlParseError(f"SDN entity {external_id} has no usable name")
    if entity_type not in SUPPORTED_ENTITY_TYPES:
        raise OfacXmlParseError(
            f"SDN entity {external_id} has unsupported sdnType {entity_type!r}"
        )

    programs: list[str] = []
    program_lists = _direct_children(elem, "programList")
    if len(program_lists) > 1:
        raise OfacXmlParseError(f"SDN entity {external_id} has multiple programList nodes")
    if program_lists:
        for program_elem in _direct_children(program_lists[0], "program"):
            value = (program_elem.text or "").strip()
            if value:
                programs.append(value)

    remarks = [
        (remark.text or "").strip()
        for remark in _direct_children(elem, "remarks")
        if (remark.text or "").strip()
    ]
    aliases = _parse_aliases(elem)
    eth_addresses = _parse_eth_identifiers(elem, external_id)

    # Keep useful public screening context, but do not copy street addresses,
    # dates of birth, passport numbers, or unrelated identifiers into JSONB.
    raw_record: dict[str, JsonValue] = {
        "first_name": first_name or None,
        "middle_name": middle_name or None,
        "last_name": last_name or None,
        "programs": cast(list[JsonValue], list(programs)),
        "remarks": cast(list[JsonValue], remarks),
        "aliases": aliases,
    }

    return OfacSdnEntity(
        external_id=external_id,
        entity_name=entity_name,
        entity_type=entity_type,
        programs=tuple(programs),
        program="; ".join(programs) if programs else None,
        eth_addresses=tuple(eth_addresses),
        raw_record=raw_record,
    )


def _parse_aliases(elem: ET.Element) -> list[JsonValue]:
    aliases: list[JsonValue] = []
    alias_lists = _direct_children(elem, "akaList")
    if len(alias_lists) > 1:
        raise OfacXmlParseError("SDN entity contains multiple akaList nodes")

    if not alias_lists:
        return aliases

    for aka in _direct_children(alias_lists[0], "aka"):
        fields: dict[str, JsonValue] = {}
        for child in list(aka):
            name = _local_name(child.tag)
            if len(child) == 0:
                value = (child.text or "").strip()
                if value and name in {
                    "uid", "type", "category", "firstName", "middleName",
                    "lastName", "name", "wholeName", "title",
                }:
                    fields[name] = value
        if fields:
            aliases.append(fields)

    return aliases


def _parse_eth_identifiers(
    elem: ET.Element,
    entity_uid: str,
) -> list[OfacEthIdentifier]:
    id_lists = _direct_children(elem, "idList")
    if len(id_lists) > 1:
        raise OfacXmlParseError(f"SDN entity {entity_uid} has multiple idList nodes")

    identifiers: list[OfacEthIdentifier] = []
    if not id_lists:
        return identifiers

    for identifier in _direct_children(id_lists[0], "id"):
        id_type = _one_direct_text(identifier, "idType")
        if id_type != OFAC_ETH_IDENTIFIER_TYPE:
            continue

        identifier_uid = _one_direct_text(identifier, "uid", required=True)
        address = _one_direct_text(identifier, "idNumber", required=True)
        assert identifier_uid is not None and address is not None

        if not _UID_RE.fullmatch(identifier_uid):
            raise OfacXmlParseError(
                f"Invalid identifier UID {identifier_uid!r} in entity {entity_uid}"
            )
        if not _ETH_ADDRESS_RE.fullmatch(address):
            raise OfacXmlParseError(
                f"Invalid ETH address format in entity {entity_uid}, identifier {identifier_uid}"
            )

        identifiers.append(
            OfacEthIdentifier(
                identifier_uid=identifier_uid,
                id_type=id_type,
                address=address,
                normalized_address=address.lower(),
            )
        )

    return identifiers


def _record_entity_stats(entity: OfacSdnEntity, stats: OfacSdnParseStats) -> None:
    if entity.external_id in stats._seen_entity_uids:
        raise OfacXmlParseError(f"Duplicate SDN entity UID: {entity.external_id}")
    stats._seen_entity_uids.add(entity.external_id)
    stats.entity_type_counts[entity.entity_type] += 1

    if entity.eth_addresses:
        stats.entities_with_eth_addresses += 1

    seen_in_entity: set[str] = set()
    for identifier in entity.eth_addresses:
        if identifier.identifier_uid in stats._seen_eth_identifier_uids:
            raise OfacXmlParseError(
                f"Duplicate ETH identifier UID: {identifier.identifier_uid}"
            )
        stats._seen_eth_identifier_uids.add(identifier.identifier_uid)
        stats.eth_identifier_count += 1

        address = identifier.normalized_address
        if address in seen_in_entity:
            stats.duplicate_eth_addresses_within_entity += 1
        seen_in_entity.add(address)
        stats._address_entities[address].add(entity.external_id)
