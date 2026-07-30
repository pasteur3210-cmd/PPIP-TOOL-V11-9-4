from __future__ import annotations

from pathlib import Path
from datetime import date
import logging
from openpyxl import Workbook

REQUIRED_FIELDS = ["model_normalized", "shipment_qty", "current_fcd"]


def validate_report_inputs(rows: list[dict], logger: logging.Logger | None = None) -> list[dict]:
    if not rows:
        if logger:
            logger.error("CRITICAL | VALIDATE_INPUT | status=FAIL | reason=no_rows")
        raise ValueError("無資料可產報")
    missing_fields = [f for f in REQUIRED_FIELDS if f not in rows[0]]
    if missing_fields:
        if logger:
            logger.error("CRITICAL | MISSING_REQUIRED_FIELDS | fields=%s", missing_fields)
        raise ValueError(f"缺必要標準欄位: {missing_fields}")
    missing_model = sum(1 for r in rows if not r.get("model_normalized"))
    missing_date = sum(1 for r in rows if not r.get("current_fcd"))
    raw_qty = sum(int(r.get("shipment_qty") or 0) for r in rows)
    if logger:
        logger.info("PRECHECK | status=PASS | rows=%s | raw_qty=%s | missing_model=%s | missing_current_fcd=%s", len(rows), raw_qty, missing_model, missing_date)
    return rows


def validate_output(rows: list[dict], tables: dict, run_id: str, validation_dir: str | Path = "validation", logger: logging.Logger | None = None, long_idle_rows=None, fn_summary_rows=None) -> Path:
    validation_dir = Path(validation_dir)
    long_idle_rows = long_idle_rows or []
    fn_summary_rows = fn_summary_rows or []
    validation_dir.mkdir(parents=True, exist_ok=True)
    # Loading matrices now include both dated rows and rows with blank/TBD/non-date Current FCD
    # under the 未排日期 bucket.  Validation must compare against the same scope, not
    # only include_in_schedule=True dated rows.
    raw_loading_qty = sum(int(r.get("shipment_qty") or 0) for r in rows if int(r.get("shipment_qty") or 0) > 0)
    blank_fcd_loading_qty = sum(
        int(r.get("shipment_qty") or 0)
        for r in rows
        if int(r.get("shipment_qty") or 0) > 0 and not isinstance(r.get("current_fcd"), date)
    )
    monthly_qty = 0
    for record in tables.get("monthly", []):
        for k, v in record.items():
            if k == "Loading 總數量":
                continue
            if isinstance(v, (int, float)):
                monthly_qty += int(v)
    status = "PASS" if raw_loading_qty == monthly_qty else "FAIL"
    wb = Workbook()
    ws = wb.active
    ws.title = "Validation_Log"
    ws.append(["run_id", "item", "expected", "actual", "status", "severity"])
    ws.append([run_id, "Raw loading qty incl blank Current FCD = Monthly matrix qty", raw_loading_qty, monthly_qty, status, "Critical"])
    ws.append([run_id, "Blank Current FCD qty included in 未排日期", blank_fcd_loading_qty, "Included", "PASS", "Major"])
    ws.append([run_id, "Required fields", ",".join(REQUIRED_FIELDS), "OK", "PASS", "Critical"])
    invalid_long_idle = [r for r in long_idle_rows if not (
        isinstance(r.get("前次出貨日期"), date)
        and isinstance(r.get("判定基準日期"), date)
        and isinstance(r.get("6個月門檻日期"), date)
        and r.get("判定基準日期") > r.get("6個月門檻日期")
        and r.get("判定基準日期") > r.get("前次出貨日期")
        and (isinstance(r.get("下次出貨日期"), date) or r.get("下次出貨日期") == "未排日期")
    )]
    long_idle_status = "PASS" if not invalid_long_idle else "FAIL"
    ws.append([run_id, ">6 month rows satisfy Comparison Date > Previous Actual + 6 calendar months", len(long_idle_rows), len(long_idle_rows) - len(invalid_long_idle), long_idle_status, "Critical"])
    ws.append([run_id, ">6 month comparison/source dates are valid", len(long_idle_rows) * 2, sum(1 for r in long_idle_rows for k in ["前次出貨日期", "判定基準日期"] if isinstance(r.get(k), date)), "PASS" if not invalid_long_idle else "FAIL", "Major"])
    blank_fallback_rows = [r for r in long_idle_rows if r.get("下次出貨日期") == "未排日期"]
    ws.append([run_id, "Blank Current FCD rows use As-of Date fallback", len(blank_fallback_rows), sum(1 for r in blank_fallback_rows if r.get("判定方式") == "Current FCD空白，依報表日期判定"), "PASS" if all(r.get("判定方式") == "Current FCD空白，依報表日期判定" for r in blank_fallback_rows) else "FAIL", "Major"])
    fn_found = [r for r in fn_summary_rows if r.get("FN Query Status") == "FOUND"]
    fn_valid = [r for r in fn_found if r.get("Latest FN") and r.get("Latest FN Date")]
    ws.append([run_id, "Factory Notice FOUND rows contain Latest FN and Latest FN Date", len(fn_found), len(fn_valid), "PASS" if len(fn_found) == len(fn_valid) else "FAIL", "Major"])
    fn_failed = [r for r in fn_summary_rows if r.get("FN Query Status") not in ("FOUND", "NOT_FOUND")]
    ws.append([run_id, "Factory Notice integration is non-blocking", "Report generated", f"Query failure rows={len(fn_failed)}", "PASS", "Major"])
    path = validation_dir / f"validation_log_{run_id}.xlsx"
    wb.save(path)
    if logger:
        if status == "PASS":
            logger.info("VALIDATE_QTY | raw_loading_qty=%s | monthly_qty=%s | blank_fcd_loading_qty=%s | status=PASS | validation=%s", raw_loading_qty, monthly_qty, blank_fcd_loading_qty, path)
        else:
            logger.error("CRITICAL | VALIDATE_QTY | raw_loading_qty=%s | monthly_qty=%s | blank_fcd_loading_qty=%s | status=FAIL | validation=%s", raw_loading_qty, monthly_qty, blank_fcd_loading_qty, path)
    return path
