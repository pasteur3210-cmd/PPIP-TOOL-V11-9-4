from core.normalizer import _resolve_pn, normalize_backlog


def test_extract_model_raw_with_space():
    pn, source = _resolve_pn(None, "VR-3033u-CTU-P1 (732128-004)")
    assert pn == "732128-004"
    assert source == "MODEL_RAW"


def test_extract_model_raw_without_space():
    pn, source = _resolve_pn(None, "GRG-4362-CTN-P1(738124-006)")
    assert pn == "738124-006"
    assert source == "MODEL_RAW"


def test_explicit_pn_has_priority():
    pn, source = _resolve_pn("740113-013", "MODEL-X (738124-006)")
    assert pn == "740113-013"
    assert source == "SOURCE_PN"


def test_normalize_backlog_propagates_pn():
    rows = [{
        "Model": "VR-3033u-CTU-P1 (732128-004)",
        "Q'ty of shipment": 10,
        "Current FCD": "2026/08/01",
    }]
    out = normalize_backlog(rows)
    assert out[0]["pn"] == "732128-004"
    assert out[0]["pn_source"] == "MODEL_RAW"
