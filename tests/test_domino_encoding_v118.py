import pytest

from integrations.factory_notice_browser import (
    decode_domino_response,
    DominoEncodingError,
)
from core.normalizer import PN_PATTERN


def test_decode_utf8_xml():
    raw = '<?xml version="1.0" encoding="UTF-8"?><viewentries>測試</viewentries>'.encode("utf-8")
    text, encoding, source = decode_domino_response(raw, "text/xml; charset=UTF-8")
    assert "測試" in text
    assert source == "http_content_type"


def test_decode_cp950_fallback():
    raw = "<viewentries>中文測試</viewentries>".encode("cp950")
    text, encoding, source = decode_domino_response(raw, "text/xml")
    assert "中文測試" in text
    assert encoding.lower() in ("cp950", "big5")


def test_decode_big5_xml_declaration():
    raw = '<?xml version="1.0" encoding="Big5"?><viewentries>中文</viewentries>'.encode("big5")
    text, encoding, source = decode_domino_response(raw, "text/xml")
    assert "中文" in text
    assert source == "xml_declaration"


def test_decode_http_charset_priority():
    raw = "<viewentries>中文</viewentries>".encode("cp950")
    text, encoding, source = decode_domino_response(raw, "text/xml; charset=cp950")
    assert "中文" in text
    assert source == "http_content_type"


def test_shared_pn_pattern():
    assert PN_PATTERN.search("VR-3033u-CTU-P1 (732128-004)").group(1) == "732128-004"
    assert PN_PATTERN.search("GRG-4362-CTN-P1(738124-006)").group(1) == "738124-006"


def test_invalid_body_type_raises():
    with pytest.raises(DominoEncodingError):
        decode_domino_response("not-bytes", "text/xml")
