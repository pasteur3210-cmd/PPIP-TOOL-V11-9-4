import pandas as pd
import pytest

from integrations.factory_notice_connector import (
    parse_search_view_xml,
    sanitize_sensitive_text,
    enrich_date_loading_with_latest_fn,
)
from integrations import factory_notice_browser as fb


def test_multiple_latest_kept():
    xml = """<?xml version="1.0"?><viewentries>
    <viewentry><entrydata columnnumber="0"><text>FN-A</text></entrydata><entrydata columnnumber="5"><datetime>20260608T100000,00</datetime></entrydata></viewentry>
    <viewentry><entrydata columnnumber="0"><text>FN-B</text></entrydata><entrydata columnnumber="5"><datetime>20260608T090000,00</datetime></entrydata></viewentry>
    </viewentries>"""
    # Different timestamps are different Created Date values in Domino datetime,
    # so only exact max datetime is latest.
    r = parse_search_view_xml(xml, "738121-002")
    assert r.latest_fn == "FN-A"
    assert r.query_status == "FOUND"


def test_redacts_ltpa_and_cookie():
    raw = "cookie: LtpaToken=SECRET123; Other=X\nAuthorization: Bearer ABCDEF"
    safe = sanitize_sensitive_text(raw)
    assert "SECRET123" not in safe
    assert "ABCDEF" not in safe
    assert "[REDACTED]" in safe


def test_endpoint_restricted():
    fb._validate_fn_endpoint("https://intranet2.comtrend.com/abc")
    with pytest.raises(ValueError):
        fb._validate_fn_endpoint("https://example.com/abc")


def test_date_loading_disabled_preserves_rows_and_qty():
    df = pd.DataFrame([
        {"region":"NA","factory":"F1","model_normalized":"M1","pn":"738121-002","Loading 總數量":100},
        {"region":"NA","factory":"F1","model_normalized":"M2","pn":"738121-003","Loading 總數量":200},
    ])
    out, summary, stats = enrich_date_loading_with_latest_fn(df, enabled=False)
    assert len(out) == 2
    assert stats["qty_before"] == 300
    assert stats["qty_after"] == 300
    assert "Latest FN" in out.columns
