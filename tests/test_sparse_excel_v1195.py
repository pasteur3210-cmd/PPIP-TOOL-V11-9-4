from datetime import date
from zipfile import ZipFile

from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font

from collectors.backlog_reader import _read_excel_file_with_openpyxl
from core.long_idle_analyzer import analyze_long_idle_models


def test_sparse_backlog_and_history(tmp_path):
    path = tmp_path / 'NA.xlsx'
    wb = Workbook()
    ws = wb.active
    ws.append(['Model', 'Current FCD', "Q'ty of shipment"] + ['Extra'] * 9)
    ws.append(['MODEL-A', date(2026, 12, 1), 10])
    ws.cell(1000, 1, 'MODEL-B').font = Font(strike=True)
    ws.cell(1000, 2, date(2026, 12, 1))
    for col in range(1, 7):
        ws.cell(2, col).fill = PatternFill('solid', fgColor='00FF00')
    ws['XFD73'] = 12345
    ws['A1048576'].font = Font(bold=True)
    hist = wb.create_sheet('Finished 2023')
    hist.append(['Model', 'Actual date'])
    hist.cell(1000, 1, 'MODEL-A')
    hist.cell(1000, 2, date(2023, 1, 1))
    hist['XFD73'] = 12345
    wb.save(path)
    rows = _read_excel_file_with_openpyxl(path, 'NA')
    assert [r['__excel_row'] for r in rows] == [2, 1000]
    assert rows[0]['__is_shipped'] and rows[1]['__is_strikethrough']
    z = tmp_path / 'backlog.zip'
    with ZipFile(z, 'w') as archive:
        archive.write(path, path.name)
    _, stats = analyze_long_idle_models(z, date(2026, 12, 4))
    assert stats['history_valid_actual_rows'] == 1
    assert stats['future_rows_scanned'] == 2


def test_named_far_column_retained(tmp_path):
    path = tmp_path / 'NA.xlsx'
    wb = Workbook()
    ws = wb.active
    ws.append(['Model', 'Current FCD'])
    ws['AZ1'] = 'Additional field'
    ws['A2'] = 'MODEL-A'
    ws['AZ2'] = 'keep'
    wb.save(path)
    assert _read_excel_file_with_openpyxl(path, 'NA')[0]['Additional field'] == 'keep'
