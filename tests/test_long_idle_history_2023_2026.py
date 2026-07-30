from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

from openpyxl import Workbook

from core.long_idle_analyzer import (
    FINISHED_YEARS,
    _finished_sheet_year,
    analyze_long_idle_models,
)


def _save_backlog(path: Path, *, include_2023=True, include_2024=True):
    wb = Workbook()
    ws = wb.active
    ws.title = "Jul24"
    ws.append(["Model", "Q'ty of shipment", "Current FCD"])
    ws.append(["MODEL-A-P1 (123456-001)", 100, datetime(2026, 9, 1)])

    if include_2023:
        ws23 = wb.create_sheet("Finished 2023")
        ws23.append(["Model Name", "Actual date"])
        ws23.append(["MODEL-A-P1 (123456-001)", datetime(2023, 1, 15)])

    if include_2024:
        ws24 = wb.create_sheet("finished_2024")
        ws24.append(["Model Name", "Actual date"])
        # Deliberately use a 2025 date inside Finished 2024.
        # The analyzer must use Actual date, not the sheet-name year.
        ws24.append(["MODEL-A-P2 (123456-002)", datetime(2025, 12, 1)])

    ws25 = wb.create_sheet("Finished-2025")
    ws25.append(["Model Name", "Actual date"])
    ws25.append(["MODEL-A-P1 (123456-001)", datetime(2025, 6, 1)])

    ws26 = wb.create_sheet("Finished 2026")
    ws26.append(["Model Name", "Actual date"])
    ws26.append(["MODEL-A-P1 (123456-001)", None])

    wb.save(path)


def _make_zip(tmp_path: Path, *, include_2023=True, include_2024=True) -> Path:
    xlsx = tmp_path / "NA_Backlog.xlsx"
    _save_backlog(xlsx, include_2023=include_2023, include_2024=include_2024)
    zip_path = tmp_path / "backlog.zip"
    with ZipFile(zip_path, "w") as zf:
        zf.write(xlsx, xlsx.name)
    return zip_path


def test_supported_years():
    assert FINISHED_YEARS == (2023, 2024, 2025, 2026)


def test_finished_sheet_name_variants():
    assert _finished_sheet_year("Finished 2023") == 2023
    assert _finished_sheet_year("finished_2024") == 2024
    assert _finished_sheet_year("Finished-2025") == 2025
    assert _finished_sheet_year(" FINISHED 2026 ") == 2026
    assert _finished_sheet_year("Finished 2022") is None


def test_latest_actual_date_across_2023_2026(tmp_path):
    zip_path = _make_zip(tmp_path)
    rows, stats = analyze_long_idle_models(zip_path, date(2026, 7, 30))

    assert stats["finished_sheets_found_by_year"] == {
        2023: 1, 2024: 1, 2025: 1, 2026: 1
    }
    assert len(rows) == 1
    # Latest valid Actual date is 2025-12-01 from Finished 2024,
    # proving the code does not derive the date from the sheet year.
    assert rows[0]["前次出貨日期"] == date(2025, 12, 1)
    assert rows[0]["前次來源Sheet"] == "finished_2024"
    assert rows[0]["下次出貨日期"] == date(2026, 9, 1)


def test_missing_2023_2024_is_non_blocking(tmp_path):
    zip_path = _make_zip(tmp_path, include_2023=False, include_2024=False)
    rows, stats = analyze_long_idle_models(zip_path, date(2026, 7, 30))

    assert stats["finished_sheets_missing_by_year"][2023] == 1
    assert stats["finished_sheets_missing_by_year"][2024] == 1
    assert stats["finished_sheets_found_by_year"][2025] == 1
    assert stats["finished_sheets_found_by_year"][2026] == 1
    assert len(rows) == 1
