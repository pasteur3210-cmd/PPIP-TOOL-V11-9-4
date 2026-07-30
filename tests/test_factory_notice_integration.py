from pathlib import Path

from integrations.factory_notice_connector import (
    extract_pn_from_model,
    normalize_pn,
    parse_search_view_xml,
)


def test_pn_extraction():
    assert extract_pn_from_model("GRG-4362-CTN-P1 (738124-006)") == "738124-006"
    assert normalize_pn("PN: 732128-004") == "732128-004"


def test_latest_fn_by_created_date():
    xml = """<viewentries>
      <viewentry><entrydata columnnumber='0'><text>FN202409018-A</text></entrydata><entrydata columnnumber='5'><datetime>20240927T000000</datetime></entrydata></viewentry>
      <viewentry><entrydata columnnumber='0'><text>FN202605005-N</text></entrydata><entrydata columnnumber='5'><datetime>20260521T000000</datetime></entrydata></viewentry>
      <viewentry><entrydata columnnumber='0'><text>FN202601025-A</text></entrydata><entrydata columnnumber='5'><datetime>20260127T000000</datetime></entrydata></viewentry>
    </viewentries>"""
    result = parse_search_view_xml(xml, pn="732128-004")
    assert result.query_status == "FOUND"
    assert result.latest_fn == "FN202605005-N"
    assert result.latest_fn_date == "2026/05/21"
    assert result.matched_count == 3


def test_invalid_xml_does_not_raise():
    result = parse_search_view_xml("<html>login</html", pn="732128-004")
    assert result.query_status in {"NOT_FOUND", "INVALID_XML"}
