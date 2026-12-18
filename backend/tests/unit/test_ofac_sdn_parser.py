"""Tests for the streaming legacy OFAC SDN.XML parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.ingesters.ofac_sdn_parser import (
    ETHEREUM_MAINNET_CHAIN_ID,
    OFAC_SDN_NAMESPACE,
    OfacSdnXmlParser,
    OfacXmlParseError,
)


def xml_document(entries: str, record_count: int | None = None) -> str:
    if record_count is None:
        record_count = entries.count("<sdnEntry>")
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<sdnList xmlns="{OFAC_SDN_NAMESPACE}">
  <publshInformation>
    <Publish_Date>12/18/2026</Publish_Date>
    <Record_Count>{record_count}</Record_Count>
  </publshInformation>
  {entries}
</sdnList>'''


def entity(
    uid: str,
    first_name: str,
    last_name: str,
    entity_type: str,
    *,
    identifiers: str = "",
    programs: str = "<program>TEST</program>",
    extra: str = "",
) -> str:
    return f'''<sdnEntry>
      <uid>{uid}</uid>
      {f"<firstName>{first_name}</firstName>" if first_name else ""}
      {f"<lastName>{last_name}</lastName>" if last_name else ""}
      <sdnType>{entity_type}</sdnType>
      <programList>{programs}</programList>
      {extra}
      {f"<idList>{identifiers}</idList>" if identifiers else ""}
    </sdnEntry>'''


def eth_identifier(uid: str, address: str) -> str:
    return f'''<id>
      <uid>{uid}</uid>
      <idType>Digital Currency Address - ETH</idType>
      <idNumber>{address}</idNumber>
    </id>'''


def write_xml(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "SDN.XML"
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_official_publication_metadata_and_namespace(tmp_path: Path) -> None:
    path = write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual")))
    parser = OfacSdnXmlParser(path)

    metadata = parser.read_metadata()

    assert metadata.raw_publish_date == "12/18/2026"
    assert metadata.publish_date.isoformat() == "2026-12-18"
    assert metadata.record_count == 1
    assert metadata.namespace == OFAC_SDN_NAMESPACE


def test_parses_all_four_sdn_entity_types_and_streams_records(tmp_path: Path) -> None:
    entries = "\n".join(
        [
            entity("1", "Ada", "Lovelace", "Individual"),
            entity("2", "", "Example Organization", "Entity"),
            entity("3", "", "BLUE OCEAN", "Vessel"),
            entity("4", "", "EP-TEST", "Aircraft"),
        ]
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entries)))
    parser.read_metadata()

    parsed = list(parser.iter_entities())

    assert [item.entity_type for item in parsed] == [
        "Individual", "Entity", "Vessel", "Aircraft"
    ]
    assert [item.entity_name for item in parsed] == [
        "Ada Lovelace", "Example Organization", "BLUE OCEAN", "EP-TEST"
    ]
    assert parser.stats is not None and parser.stats.finalized
    assert parser.stats.parsed_record_count == 4
    assert dict(parser.stats.entity_type_counts) == {
        "Individual": 1, "Entity": 1, "Vessel": 1, "Aircraft": 1
    }


def test_extracts_only_exact_eth_identifier_and_preserves_identifier_uid(
    tmp_path: Path,
) -> None:
    address = "0x252a8bd2319d8a555b872990601221b3a2053bce"
    ids = f'''<id><uid>100</uid><idType>Digital Currency Address - XBT</idType>
      <idNumber>not-an-eth-address</idNumber></id>
      {eth_identifier("101", address)}'''
    parser = OfacSdnXmlParser(
        write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual", identifiers=ids)))
    )
    parser.read_metadata()
    parsed = list(parser.iter_entities())

    assert len(parsed[0].eth_addresses) == 1
    identifier = parsed[0].eth_addresses[0]
    assert identifier.identifier_uid == "101"
    assert identifier.id_type == "Digital Currency Address - ETH"
    assert identifier.address == address
    assert identifier.normalized_address == address.lower()
    assert identifier.chain_id == ETHEREUM_MAINNET_CHAIN_ID


def test_preserves_multiple_eth_addresses_and_programs(tmp_path: Path) -> None:
    first = "0x252a8bd2319d8a555b872990601221b3a2053bce"
    second = "0x1CAb8177ACe78b1B6B1c393371F4f2dCAE40CbEB"
    ids = eth_identifier("101", first) + eth_identifier("102", second)
    entries = entity(
        "1", "Ada", "Lovelace", "Individual", identifiers=ids,
        programs="<program>CYBER2</program><program>HRIT-IR</program>",
        extra="<remarks>Public source remark</remarks>",
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entries)))
    parser.read_metadata()
    parsed = list(parser.iter_entities())

    assert len(parsed[0].eth_addresses) == 2
    assert parsed[0].programs == ("CYBER2", "HRIT-IR")
    assert parsed[0].program == "CYBER2; HRIT-IR"
    assert parsed[0].raw_record["remarks"] == ["Public source remark"]


def test_preserves_cross_entity_shared_address_relationships(tmp_path: Path) -> None:
    shared = "0x761edd1234567890123456789012345678903510"
    entries = entity(
        "1", "Ilya", "BOYKOV", "Individual", identifiers=eth_identifier("101", shared)
    ) + entity(
        "2", "Vitold", "OBERTAS", "Individual", identifiers=eth_identifier("102", shared)
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entries)))
    parser.read_metadata()
    parsed = list(parser.iter_entities())

    assert len(parsed) == 2
    assert parsed[0].eth_addresses[0].normalized_address == parsed[1].eth_addresses[0].normalized_address
    assert parser.stats is not None
    assert parser.stats.shared_eth_address_count == 1


def test_reports_duplicate_address_inside_same_entity_without_dropping_source_ids(
    tmp_path: Path,
) -> None:
    address = "0x761edd1234567890123456789012345678903510"
    ids = eth_identifier("101", address) + eth_identifier("102", address)
    parser = OfacSdnXmlParser(
        write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual", identifiers=ids)))
    )
    parser.read_metadata()
    parsed = list(parser.iter_entities())

    assert [item.identifier_uid for item in parsed[0].eth_addresses] == ["101", "102"]
    assert parser.stats is not None
    assert parser.stats.duplicate_eth_addresses_within_entity == 1


def test_preserves_aliases_but_does_not_copy_street_addresses_or_other_ids(
    tmp_path: Path,
) -> None:
    extra = '''
      <akaList><aka><uid>501</uid><type>a.k.a.</type><category>weak</category>
        <lastName>Example Alias</lastName></aka></akaList>
      <addressList><address><uid>601</uid><address1>Private Street 123</address1>
        <country>US</country></address></addressList>
    '''
    parser = OfacSdnXmlParser(
        write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual", extra=extra)))
    )
    parser.read_metadata()
    parsed = list(parser.iter_entities())
    raw = parsed[0].raw_record

    assert raw["aliases"] == [{"uid": "501", "type": "a.k.a.", "category": "weak", "lastName": "Example Alias"}]
    assert "addressList" not in raw
    assert "Private Street 123" not in str(raw)


@pytest.mark.parametrize("bad_entity", [
    entity("", "Ada", "Lovelace", "Individual"),
    entity("1", "", "", "Individual"),
    entity("1", "Ada", "Lovelace", "UnknownType"),
])
def test_rejects_missing_required_entity_fields_and_unknown_type(
    tmp_path: Path, bad_entity: str,
) -> None:
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(bad_entity)))
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError):
        list(parser.iter_entities())


def test_rejects_invalid_eth_address(tmp_path: Path) -> None:
    entries = entity(
        "1", "Ada", "Lovelace", "Individual",
        identifiers=eth_identifier("101", "0x1234"),
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entries)))
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError, match="Invalid ETH address"):
        list(parser.iter_entities())


def test_rejects_missing_eth_identifier_uid(tmp_path: Path) -> None:
    ids = '''<id><idType>Digital Currency Address - ETH</idType>
      <idNumber>0x252a8bd2319d8a555b872990601221b3a2053bce</idNumber></id>'''
    parser = OfacSdnXmlParser(
        write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual", identifiers=ids)))
    )
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError, match="uid"):
        list(parser.iter_entities())


def test_rejects_duplicate_entity_uid(tmp_path: Path) -> None:
    entry = entity("1", "Ada", "Lovelace", "Individual")
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entry + entry)))
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError, match="Duplicate SDN entity UID"):
        list(parser.iter_entities())


def test_rejects_duplicate_eth_identifier_uid(tmp_path: Path) -> None:
    address_one = "0x252a8bd2319d8a555b872990601221b3a2053bce"
    address_two = "0x1CAb8177ACe78b1B6B1c393371F4f2dCAE40CbEB"
    entries = entity(
        "1", "Ada", "Lovelace", "Individual",
        identifiers=eth_identifier("101", address_one) + eth_identifier("101", address_two),
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entries)))
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError, match="Duplicate ETH identifier UID"):
        list(parser.iter_entities())


def test_rejects_record_count_mismatch_at_end_of_iteration(tmp_path: Path) -> None:
    entries = entity("1", "Ada", "Lovelace", "Individual")
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entries, record_count=2)))
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError, match="Record_Count mismatch"):
        list(parser.iter_entities())


def test_rejects_wrong_namespace(tmp_path: Path) -> None:
    wrong = xml_document(entity("1", "Ada", "Lovelace", "Individual")).replace(
        OFAC_SDN_NAMESPACE, "https://example.invalid/wrong"
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, wrong))
    with pytest.raises(OfacXmlParseError, match="namespace"):
        parser.read_metadata()


def test_rejects_malformed_xml(tmp_path: Path) -> None:
    malformed = xml_document(entity("1", "Ada", "Lovelace", "Individual")).replace(
        "</sdnList>", ""
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, malformed))
    parser.read_metadata()
    with pytest.raises(OfacXmlParseError, match="Malformed OFAC XML"):
        list(parser.iter_entities())


def test_requires_metadata_before_iteration(tmp_path: Path) -> None:
    parser = OfacSdnXmlParser(
        write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual")))
    )
    with pytest.raises(OfacXmlParseError, match="read_metadata"):
        list(parser.iter_entities())


def test_rejects_file_that_changes_between_passes(tmp_path: Path) -> None:
    path = write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual")))
    parser = OfacSdnXmlParser(path)
    parser.read_metadata()
    path.write_text(xml_document(entity("1", "Ada", "Changed", "Individual")), encoding="utf-8")
    with pytest.raises(OfacXmlParseError, match="changed between parser passes"):
        list(parser.iter_entities())


def test_rejects_empty_or_oversized_file(tmp_path: Path) -> None:
    empty = tmp_path / "empty.xml"
    empty.write_bytes(b"")
    with pytest.raises(OfacXmlParseError, match="empty"):
        OfacSdnXmlParser(empty)

    path = write_xml(tmp_path, xml_document(entity("1", "Ada", "Lovelace", "Individual")))
    with pytest.raises(OfacXmlParseError, match="limit"):
        OfacSdnXmlParser(path, max_xml_bytes=10)


def test_rejects_doctype_and_entity_declarations(tmp_path: Path) -> None:
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE sdnList [<!ENTITY x "expanded">]>
<sdnList xmlns="{OFAC_SDN_NAMESPACE}">
  <publshInformation><Publish_Date>12/18/2026</Publish_Date><Record_Count>0</Record_Count></publshInformation>
</sdnList>'''
    path = write_xml(tmp_path, xml)
    with pytest.raises(OfacXmlParseError, match="DTD and entity"):
        OfacSdnXmlParser(path)


def test_includes_middle_name_when_present(tmp_path: Path) -> None:
    entry = entity("1", "Ada", "Lovelace", "Individual").replace(
        "<lastName>Lovelace</lastName>",
        "<middleName>Augusta</middleName><lastName>Lovelace</lastName>",
    )
    parser = OfacSdnXmlParser(write_xml(tmp_path, xml_document(entry)))
    parser.read_metadata()
    parsed = list(parser.iter_entities())

    assert parsed[0].entity_name == "Ada Augusta Lovelace"
    assert parsed[0].raw_record["middle_name"] == "Augusta"
