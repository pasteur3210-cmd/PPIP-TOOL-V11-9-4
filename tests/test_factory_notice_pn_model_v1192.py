from reports.dvt_report_writer import (
    _build_report_pn_model_map,
    _prepare_factory_notice_latest_rows,
)

def test_model_name_second_column_and_one_pn_one_row():
    report_rows = [
        {"pn": "732134-001", "model_normalized": "MODEL-A", "model_raw": "MODEL-A (732134-001)"},
    ]
    fn_rows = [
        {"PN": "732134-001", "Latest FN": "FN-A", "Latest FN Date": "2026/01/27",
         "FN Query Status": "MULTIPLE_LATEST", "Matched FN Count": 21,
         "Model Name": "WRONG-FN-MODEL-1", "工單單號": "PO# 1", "生產數量": "100"},
        {"PN": "732134-001", "Latest FN": "FN-B", "Latest FN Date": "2026/01/27",
         "FN Query Status": "MULTIPLE_LATEST", "Matched FN Count": 21,
         "Model Name": "WRONG-FN-MODEL-2", "工單單號": "PO# 2", "生產數量": "200"},
    ]
    out, conflicts = _prepare_factory_notice_latest_rows(fn_rows, report_rows)
    assert len(out) == 1
    assert list(out[0].keys())[:2] == ["PN", "Model Name"]
    assert out[0]["Model Name"] == "MODEL-A"
    assert out[0]["Latest FN"] == "FN-A\nFN-B"
    assert out[0]["工單單號"] == "PO# 1\nPO# 2"
    assert out[0]["生產數量"] == "100\n200"
    assert conflicts == {}

def test_no_extra_pn_from_fn_detail():
    report_rows = [{"pn": "732134-001", "model_normalized": "MODEL-A"}]
    fn_rows = [
        {"PN": "732134-001", "Latest FN": "FN-A"},
    ]
    out, _ = _prepare_factory_notice_latest_rows(fn_rows, report_rows)
    assert [r["PN"] for r in out] == ["732134-001"]

def test_model_conflict_logged_as_conflict_data():
    report_rows = [
        {"pn": "732134-001", "model_normalized": "MODEL-A"},
        {"pn": "732134-001", "model_normalized": "MODEL-B"},
    ]
    mapping, conflicts = _build_report_pn_model_map(report_rows)
    assert mapping["732134-001"] == "MODEL-A"
    assert conflicts["732134-001"] == ["MODEL-A", "MODEL-B"]
