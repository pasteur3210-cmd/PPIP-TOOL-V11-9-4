from integrations.factory_notice_connector import (
    parse_factory_notice_detail_html,
    parse_search_view_xml,
)

DETAIL_HTML = """
<html><body>
<table>
<tr><th>Part Number / Description</th><th>Order Number</th><th>Quantity</th></tr>
<tr><td>738121-002</td><td>PO# 14042569</td><td>1000</td></tr>
<tr><td>738121-002</td><td>PO# 14042825</td><td>1000</td></tr>
</table>
<div>變更原因及注意事項 The reasons for the change and important notes:</div>
<div>ECR-240172 (PAK1M 838121-002)</div>
<div>TP 料號由 680053-931 變更為 680053-949</div>
<div>TE 料號由 680053-932 變更為 680053-950</div>
<div>變更事項 The changes:</div>
<table><tr><td><input type="checkbox">取消工單</td></tr>
<tr><td><input type="checkbox" checked>ECR/ECO用料變更 依循文件 ECR No.: ECR-240172</td></tr></table>
<div>作業方式變更 Procedure Change :</div>
<div>生產用料變更明細 Production Material Change Details:</div>
<div>用料變更導入時間 Material Change Implementation Timing</div>
<table>
<tr><td><input type="checkbox" checked>本工單產品全數變更</td></tr>
<tr><td>PAK1 : 738121-002 , 零件位置Part Location: 變更 TP & TE</td></tr>
<tr><td><input type="checkbox">舊料用完後切替</td></tr>
</table>
<div>退料明細 Return Material Details</div>
</body></html>
"""


def test_detail_order_and_quantity():
    d = parse_factory_notice_detail_html(DETAIL_HTML, "FN202409019-A")
    assert d["工單單號"] == "PO# 14042569\nPO# 14042825"
    assert d["生產數量"] == "1000\n1000"


def test_detail_reason():
    d = parse_factory_notice_detail_html(DETAIL_HTML)
    assert "ECR-240172" in d["變更原因及注意事項"]
    assert "680053-949" in d["變更原因及注意事項"]


def test_checked_changes_only():
    d = parse_factory_notice_detail_html(DETAIL_HTML)
    assert "ECR/ECO用料變更" in d["變更事項"]
    assert "取消工單" not in d["變更事項"]


def test_procedure_blank():
    d = parse_factory_notice_detail_html(DETAIL_HTML)
    assert d["作業方式變更"] == ""


def test_checked_timing_and_detail():
    d = parse_factory_notice_detail_html(DETAIL_HTML)
    assert "本工單產品全數變更" in d["用料變更導入時間"]
    assert "PAK1" in d["用料變更導入時間"]
    assert "舊料用完後切替" not in d["用料變更導入時間"]


def test_search_xml_keeps_unid_url():
    xml = """<?xml version="1.0"?><viewentries>
    <viewentry unid="ABC123">
      <entrydata columnnumber="0"><text>FN202409019-A</text></entrydata>
      <entrydata columnnumber="5"><datetime>20240930T120000,00</datetime></entrydata>
    </viewentry></viewentries>"""
    r = parse_search_view_xml(xml, "738121-002")
    assert r.latest_fn == "FN202409019-A"
    assert "ABC123?OpenDocument" in r.latest_fn_urls
