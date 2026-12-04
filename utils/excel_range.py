"""Sparse worksheet access for normal-mode openpyxl worksheets."""
from time import perf_counter


def populated(value):
    return value is not None and str(value).strip() != ""


def sheet_headers(ws, logger=None):
    # Normal-mode openpyxl stores only instantiated cells in this mapping.
    cells = ws._cells
    width = max((c for (r, c), cell in cells.items()
                 if r == 1 and populated(cell.value)), default=0)
    if logger:
        logger.info("EXCEL_EFFECTIVE_RANGE | sheet=%s | raw_rows=%s | raw_cols=%s | header_cols=%s",
                    ws.title, ws.max_row, ws.max_column, width)
        if ws.max_column > width:
            logger.warning("EXCEL_ABNORMAL_RANGE_WARNING | sheet=%s | ignored_unheaded_cols=%s",
                           ws.title, ws.max_column - width)
    return [cells[(1, c)].value if (1, c) in cells else None
            for c in range(1, width + 1)]


def data_rows(ws, columns, logger=None):
    """Yield actual row numbers, including records after arbitrary blank gaps."""
    start = perf_counter()
    cols = set(columns)
    rows = sorted({r for (r, c), cell in ws._cells.items()
                   if r > 1 and c in cols and populated(cell.value)})
    if logger:
        logger.info("EXCEL_SHEET_SCAN_START | sheet=%s | candidate_rows=%s", ws.title, len(rows))
    for i, r in enumerate(rows, 1):
        if logger and i % 500 == 0:
            logger.info("EXCEL_READ_PROGRESS | sheet=%s | rows=%s/%s", ws.title, i, len(rows))
        yield r
    if logger:
        logger.info("EXCEL_SHEET_SCAN_DONE | sheet=%s | rows=%s | elapsed=%.3fs",
                    ws.title, len(rows), perf_counter() - start)
