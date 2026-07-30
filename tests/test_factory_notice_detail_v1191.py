from integrations.factory_notice_connector import parse_factory_notice_detail_html

HTML = """
<html><body>
<table>
<tr><td>機種名稱<br/>Model Name</td><td><input type="text" value="GRG-4361-CTU-P1"/></td></tr>
<tr><td>Part Number / Description</td><td>Order Number</td><td>Quantity</td></tr>
<tr><td>738121-002</td><td><input type="text" value="PO# 14042569"/></td><td><input type="text" value="1000"/></td></tr>
</table>
<div>變更原因及注意事項 The reasons for the change and important notes:</div>
<div>ECR No.: <input type="text" value="ECR-240172"/></div>
<div>變更事項 The changes:</div>
<table><tr><td><input type="checkbox" checked/>ECR/ECO用料變更 依循文件 ECR No.: <input type="text" value="ECR-240172"/></td></tr></table>
<div>作業方式變更 Procedure Change :</div><div>:</div>
<div>生產用料變更明細 Production Material Change Details:</div>
<div>用料變更導入時間 Material Change Implementation Timing</div>
<table>
<tr><td><input type="checkbox" checked/>本工單產品全數變更</td></tr>
<tr><td>PAK1 : <input type="text" value="738121-002"/> , 零件位置Part Location: <input type="text" value="變更 TP & TE"/></td></tr>
</table>
<div>退料明細 Return Material Details</div>
</body></html>
"""

def test_model_name_from_input_value():
    d = parse_factory_notice_detail_html(HTML, "FN202409019-A")
    assert d["Model Name"] == "GRG-4361-CTU-P1"

def test_order_quantity_from_input_values():
    d = parse_factory_notice_detail_html(HTML)
    assert d["工單單號"] == "PO# 14042569"
    assert d["生產數量"] == "1000"

def test_ecr_value_is_visible():
    d = parse_factory_notice_detail_html(HTML)
    assert "ECR-240172" in d["變更原因及注意事項"]

def test_empty_procedure_becomes_blank():
    d = parse_factory_notice_detail_html(HTML)
    assert d["作業方式變更"] == ""

def test_material_timing_retains_pak_pn():
    d = parse_factory_notice_detail_html(HTML)
    assert "本工單產品全數變更" in d["用料變更導入時間"]
    assert "738121-002" in d["用料變更導入時間"]
    assert "變更 TP & TE" in d["用料變更導入時間"]
