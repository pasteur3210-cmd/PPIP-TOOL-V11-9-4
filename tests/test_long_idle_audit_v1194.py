from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile
from openpyxl import Workbook
from core.long_idle_analyzer import analyze_long_idle_models, extract_part_number, normalize_model_family


def _zip_book(tmp_path: Path) -> Path:
    xlsx = tmp_path / "EU-Spain_Backlog.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Current"
    ws.append(["Model", "Q'ty of shipment", "Current FCD"])
    ws.append(["VG-8032u-DIG (301135-009)", 10, datetime(2026, 9, 24)])
    ws.append(["NO-HISTORY (999999-999)", 5, datetime(2026, 10, 1)])
    hist = wb.create_sheet("Finished 2024")
    hist.append(["Model Name", "Actual date"])
    hist.append(["VG-8032u-DIG-P1 (301135-009)", datetime(2025, 8, 25)])
    wb.save(xlsx)
    z = tmp_path / "input.zip"
    with ZipFile(z, "w") as zf:
        zf.write(xlsx, xlsx.name)
    return z


def test_helpers():
    assert extract_part_number("VG-8032u-DIG (301135-009)") == "301135-009"
    assert normalize_model_family("VG-8032u-DIG") == "VG-8032U"


def test_vg8032_and_unmatched_are_audited(tmp_path):
    rows, stats = analyze_long_idle_models(_zip_book(tmp_path), date(2026, 7, 30))
    vg = [r for r in rows if r["PN"] == "301135-009"]
    assert len(vg) == 1
    assert vg[0]["配對方式"] in {"PN精確比對", "PN＋Model精確比對"}
    audit = stats["audit_rows"]
    assert any(r["PN"] == "301135-009" and r["配對狀態"] == "MATCHED" for r in audit)
    assert any(r["PN"] == "999999-999" and r["配對狀態"] == "NO_HISTORY" for r in audit)
