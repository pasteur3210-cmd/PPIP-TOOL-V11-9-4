from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile
import calendar
import gc
import logging
import re
import shutil
import tempfile
from typing import Any

from openpyxl import load_workbook

from collectors.backlog_reader import _region_from_name

FINISHED_YEARS = (2023, 2024, 2025, 2026)
FINISHED_SHEET_PATTERN = re.compile(
    r"^finished(?:[\s_-]*)(2023|2024|2025|2026)$",
    flags=re.IGNORECASE,
)
MODEL_HEADERS = {"model", "model name"}
CURRENT_FCD_HEADERS = {"current fcd", "fcd"}
ACTUAL_DATE_HEADERS = {"actual date"}
SHIPMENT_QTY_HEADERS = {"q'ty of shipment", "qty of shipment", "shipment qty", "shipment_qty"}
PN_PATTERN_LONG_IDLE = re.compile(r"(?<!\d)(\d{6}-\d{3})(?!\d)")


def _norm_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).lower()



def _finished_sheet_year(sheet_name: Any) -> int | None:
    """Return supported Finished-sheet year, accepting case/space/_/- variants."""
    normalized = str(sheet_name or "").strip()
    match = FINISHED_SHEET_PATTERN.fullmatch(normalized)
    return int(match.group(1)) if match else None


def normalize_model_name(value: Any) -> str:
    """Return the model-family key used only by the >6-month analysis.

    Example:
      GRG-4362-CTN-P1 (738124-006) -> GRG-4362-CTN

    Rules are intentionally conservative:
    1) remove one or more trailing parenthetical part-number / note groups;
    2) remove a trailing production revision suffix -P<number>;
    3) normalize whitespace, preserve other meaningful suffixes (CTN, ALE, DIG, etc.).
    """
    text = re.sub(r"\s+", " ", str(value or "").strip())
    while re.search(r"\s*\([^()]*\)\s*$", text):
        text = re.sub(r"\s*\([^()]*\)\s*$", "", text).strip()
    text = re.sub(r"-P\d+\s*$", "", text, flags=re.IGNORECASE).strip()
    return text




def extract_part_number(value: Any) -> str:
    """Extract a 6-digit + 3-digit PN from a model string."""
    match = PN_PATTERN_LONG_IDLE.search(str(value or ""))
    return match.group(1) if match else ""


def normalize_model_family(value: Any) -> str:
    """Return a conservative model-series key for audit/fallback matching.

    Examples: VG-8032u-DIG -> VG-8032U; VG-8032u -> VG-8032U.
    Family fallback is accepted only when exactly one history model is found,
    preventing broad/ambiguous automatic matches.
    """
    exact = normalize_model_name(value).upper().strip()
    parts = exact.split("-")
    if len(parts) >= 3 and re.fullmatch(r"[A-Z]{2,8}", parts[-1] or ""):
        return "-".join(parts[:-1])
    return exact

def _to_date(value: Any) -> date | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if text.upper() in {"TBD", "NA", "N/A", "-"}:
        return None
    try:
        # Keep dependency surface small; openpyxl normally returns datetime for Excel dates.
        return datetime.fromisoformat(text.replace("/", "-")).date()
    except Exception:
        return None


def _to_qty(value: Any) -> int:
    if value is None or str(value).strip() == "":
        return 0
    try:
        text = str(value).replace(",", "").strip()
        if text.upper() in {"TBD", "NA", "N/A", "-"}:
            return 0
        return int(float(text))
    except Exception:
        return 0


def _find_col(headers: list[str], candidates: set[str]) -> int | None:
    for idx, header in enumerate(headers, start=1):
        if _norm_header(header) in candidates:
            return idx
    return None


def _add_months(d: date, months: int) -> date:
    target_month = d.month - 1 + months
    year = d.year + target_month // 12
    month = target_month % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _calendar_gap_text(start: date, end: date) -> str:
    """Human-readable whole-month plus day remainder, without external dependencies."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    anchor = _add_months(start, max(months, 0))
    if anchor > end:
        months -= 1
        anchor = _add_months(start, max(months, 0))
    days = (end - anchor).days
    return f"{months}個月{days}天"


def _safe_cleanup(path: Path, logger: logging.Logger | None) -> None:
    try:
        gc.collect()
        shutil.rmtree(path, ignore_errors=True)
    except Exception as exc:
        if logger:
            logger.debug("SIX_MONTH_TEMP_CLEANUP_WARNING | path=%s | error=%s", path, exc)


def analyze_long_idle_models(zip_path, as_of_date, logger: logging.Logger | None = None) -> tuple[list[dict], dict]:
    """Analyze gaps between last finished Actual date and next first-sheet Current FCD.

    The analysis is isolated from the existing loading pipeline: it independently reads
    the first sheet plus all available Finished 2023-2026 sheets from each workbook, so historical sheets can
    never leak into Monthly/Weekly/Date Loading totals.
    """
    zip_path = Path(zip_path)
    analysis_date = _to_date(as_of_date)
    if not analysis_date:
        raise ValueError(f"Invalid as_of_date for long idle analysis: {as_of_date!r}")
    if logger:
        logger.info(
            "LONG_IDLE_HISTORY_SCAN_START | zip=%s | as_of_date=%s | years=%s",
            zip_path, analysis_date, ",".join(str(y) for y in FINISHED_YEARS)
        )
        logger.info("SIX_MONTH_ANALYSIS_START | zip=%s | as_of_date=%s", zip_path, analysis_date)

    temp_dir = Path(tempfile.mkdtemp(prefix="ppip_long_idle_"))
    history: dict[tuple[str, str], list[dict]] = defaultdict(list)
    future: dict[tuple[str, str], list[dict]] = defaultdict(list)
    future_blank_fcd: dict[tuple[str, str], list[dict]] = defaultdict(list)
    stats = {
        "excel_files": 0,
        "finished_sheets_found": 0,
        "finished_sheets_found_by_year": {year: 0 for year in FINISHED_YEARS},
        "finished_sheets_missing_by_year": {year: 0 for year in FINISHED_YEARS},
        "history_years_requested": list(FINISHED_YEARS),
        "history_rows_scanned": 0,
        "history_valid_actual_rows": 0,
        "future_rows_scanned": 0,
        "future_valid_fcd_rows": 0,
        "future_blank_fcd_model_keys": 0,
        "blank_fcd_fallback_models": 0,
        "matched_model_keys": 0,
        "flagged_models": 0,
        "invalid_actual_date_rows": 0,
        "missing_current_fcd_rows": 0,
    }

    try:
        with ZipFile(zip_path) as zf:
            zf.extractall(temp_dir)
        files = [
            p for p in temp_dir.rglob("*")
            if p.suffix.lower() in {".xlsx", ".xlsm"}
            and not p.name.startswith("~$") and "__MACOSX" not in p.parts
        ]
        stats["excel_files"] = len(files)

        for path in sorted(files):
            region = _region_from_name(path.name)
            wb = load_workbook(path, read_only=False, data_only=True)
            try:
                sheet_names = list(wb.sheetnames)
                if not sheet_names:
                    continue
                first_sheet = sheet_names[0]
                if logger:
                    logger.info("SIX_MONTH_FIRST_SHEET_SELECTED | file=%s | region=%s | sheet=%s", path.name, region, first_sheet)

                # Read next/current shipment candidates from the workbook's left-most sheet.
                ws = wb[first_sheet]
                headers = [str(ws.cell(1, c).value or "").strip() for c in range(1, ws.max_column + 1)]
                model_col = _find_col(headers, MODEL_HEADERS)
                fcd_col = _find_col(headers, CURRENT_FCD_HEADERS)
                qty_col = _find_col(headers, SHIPMENT_QTY_HEADERS)
                if model_col and fcd_col:
                    blank_model_streak = 0
                    for r in range(2, ws.max_row + 1):
                        raw_model = ws.cell(r, model_col).value
                        if raw_model is None or str(raw_model).strip() == "":
                            blank_model_streak += 1
                            if blank_model_streak >= 100:
                                if logger:
                                    logger.debug("SIX_MONTH_FIRST_SHEET_TRAILING_BLANK_STOP | file=%s | sheet=%s | row=%s", path.name, first_sheet, r)
                                break
                            continue
                        blank_model_streak = 0
                        stats["future_rows_scanned"] += 1
                        key_model = normalize_model_name(raw_model)
                        fcd = _to_date(ws.cell(r, fcd_col).value)
                        qty = _to_qty(ws.cell(r, qty_col).value) if qty_col else 0
                        current_entry = {
                            "date": fcd,
                            "qty": qty,
                            "current_model": str(raw_model).strip(),
                            "pn": extract_part_number(raw_model),
                            "family": normalize_model_family(raw_model),
                            "source_file": path.name,
                            "source_sheet": first_sheet,
                            "excel_row": r,
                        }
                        if not fcd:
                            stats["missing_current_fcd_rows"] += 1
                            future_blank_fcd[(region, key_model)].append(current_entry)
                            if logger:
                                logger.debug("SIX_MONTH_CURRENT_FCD_MISSING | file=%s | sheet=%s | row=%s | model=%s | model_name=%s | fallback_as_of_date=%s", path.name, first_sheet, r, raw_model, key_model, analysis_date)
                            continue
                        future[(region, key_model)].append(current_entry)
                        stats["future_valid_fcd_rows"] += 1

                # Read all available Finished 2023-2026 history sheets.
                found_years_in_file = set()
                for sheet_name in sheet_names:
                    finished_year = _finished_sheet_year(sheet_name)
                    if finished_year is None:
                        continue
                    found_years_in_file.add(finished_year)
                    stats["finished_sheets_found"] += 1
                    stats["finished_sheets_found_by_year"][finished_year] += 1
                    if logger:
                        logger.info(
                            "LONG_IDLE_FINISHED_SHEET_FOUND | file=%s | region=%s | sheet=%s | year=%s",
                            path.name, region, sheet_name, finished_year
                        )
                        logger.info("FINISHED_SHEET_FOUND | file=%s | region=%s | sheet=%s", path.name, region, sheet_name)
                    ws_h = wb[sheet_name]
                    h_headers = [str(ws_h.cell(1, c).value or "").strip() for c in range(1, ws_h.max_column + 1)]
                    h_model_col = _find_col(h_headers, MODEL_HEADERS)
                    actual_col = _find_col(h_headers, ACTUAL_DATE_HEADERS)
                    if not h_model_col or not actual_col:
                        if logger:
                            logger.warning("DATA_QUALITY | FINISHED_SHEET_MISSING_COLUMN | file=%s | sheet=%s | model_col=%s | actual_date_col=%s", path.name, sheet_name, bool(h_model_col), bool(actual_col))
                        continue
                    blank_model_streak = 0
                    for r in range(2, ws_h.max_row + 1):
                        raw_model = ws_h.cell(r, h_model_col).value
                        if raw_model is None or str(raw_model).strip() == "":
                            blank_model_streak += 1
                            if blank_model_streak >= 100:
                                if logger:
                                    logger.debug("SIX_MONTH_FINISHED_TRAILING_BLANK_STOP | file=%s | sheet=%s | row=%s", path.name, sheet_name, r)
                                break
                            continue
                        blank_model_streak = 0
                        stats["history_rows_scanned"] += 1
                        key_model = normalize_model_name(raw_model)
                        actual = _to_date(ws_h.cell(r, actual_col).value)
                        if not actual:
                            stats["invalid_actual_date_rows"] += 1
                            if logger:
                                logger.debug("SIX_MONTH_HISTORY_INVALID_ACTUAL_DATE | file=%s | sheet=%s | row=%s | model=%s | model_name=%s | value=%r", path.name, sheet_name, r, raw_model, key_model, ws_h.cell(r, actual_col).value)
                            continue
                        history[(region, key_model)].append({
                            "date": actual,
                            "history_model": str(raw_model).strip(),
                            "pn": extract_part_number(raw_model),
                            "family": normalize_model_family(raw_model),
                            "source_file": path.name,
                            "source_sheet": sheet_name,
                            "excel_row": r,
                        })
                        stats["history_valid_actual_rows"] += 1

                for missing_year in FINISHED_YEARS:
                    if missing_year not in found_years_in_file:
                        stats["finished_sheets_missing_by_year"][missing_year] += 1
                        if logger:
                            logger.warning(
                                "LONG_IDLE_FINISHED_SHEET_MISSING | file=%s | region=%s | year=%s",
                                path.name, region, missing_year
                            )
            finally:
                wb.close()

        stats["future_blank_fcd_model_keys"] = len(future_blank_fcd)
        results: list[dict] = []
        audit_rows: list[dict] = []

        # Build independent history indexes. Matching priority is PN -> exact model
        # -> unique family. Family fallback is never used when ambiguous.
        history_by_pn: dict[tuple[str, str], list[dict]] = defaultdict(list)
        history_by_exact: dict[tuple[str, str], list[dict]] = defaultdict(list)
        history_by_family: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for (region, exact_model), entries in history.items():
            history_by_exact[(region, exact_model.upper())].extend(entries)
            for entry in entries:
                if entry.get("pn"):
                    history_by_pn[(region, entry["pn"])].append(entry)
                history_by_family[(region, entry.get("family") or exact_model.upper())].append(entry)

        current_keys = sorted(set(future) | set(future_blank_fcd))
        for key in current_keys:
            region, model_name = key
            all_current = list(future.get(key, [])) + list(future_blank_fcd.get(key, []))
            current_pns = sorted({x.get("pn") for x in all_current if x.get("pn")})
            family = normalize_model_family(model_name)

            hist_candidates: list[dict] = []
            match_type = ""
            match_key = ""
            for pn in current_pns:
                candidates = history_by_pn.get((region, pn), [])
                if candidates:
                    hist_candidates.extend(candidates)
                    match_type = "PN精確比對"
                    match_key = pn
            exact_candidates = list(history_by_exact.get((region, model_name.upper()), []))
            if exact_candidates:
                if hist_candidates:
                    hist_candidates.extend(exact_candidates)
                    match_type = "PN＋Model精確比對"
                    match_key = " | ".join(current_pns + [model_name])
                else:
                    hist_candidates = exact_candidates
                    match_type = "Model精確比對"
                    match_key = model_name
            if not hist_candidates:
                family_candidates = list(history_by_family.get((region, family), []))
                family_models = sorted({x["history_model"] for x in family_candidates})
                if family_candidates and len(family_models) == 1:
                    hist_candidates = family_candidates
                    match_type = "唯一系列比對"
                    match_key = family
                elif len(family_models) > 1:
                    audit_rows.append({
                        "Region": region, "Model Name": model_name, "Model Family": family,
                        "PN": " | ".join(current_pns), "配對狀態": "REVIEW",
                        "配對方式": "系列比對歧義", "配對Key": family,
                        "歷史候選機種": " | ".join(family_models),
                        "原因": "同一系列存在多個歷史機種，為避免錯配未自動判定",
                        "Current FCD狀態": "有日期" if future.get(key) else "空白",
                    })
                    stats["ambiguous_family_models"] = stats.get("ambiguous_family_models", 0) + 1
                    continue

            if not hist_candidates:
                audit_rows.append({
                    "Region": region, "Model Name": model_name, "Model Family": family,
                    "PN": " | ".join(current_pns), "配對狀態": "NO_HISTORY",
                    "配對方式": "未配對", "配對Key": "", "歷史候選機種": "",
                    "原因": "Finished 2023~2026 找不到相同PN、精確Model或唯一系列資料",
                    "Current FCD狀態": "有日期" if future.get(key) else "空白",
                })
                stats["unmatched_current_models"] = stats.get("unmatched_current_models", 0) + 1
                if logger:
                    logger.warning("LONG_IDLE_UNMATCHED_CURRENT | region=%s | model=%s | pn=%s | family=%s", region, model_name, current_pns, family)
                continue

            # Deduplicate candidates that may have been reached by multiple identical PNs.
            unique_candidates = {}
            for item in hist_candidates:
                identity = (item["source_file"], item["source_sheet"], item["excel_row"], item["date"])
                unique_candidates[identity] = item
            hist_candidates = list(unique_candidates.values())
            previous = max(hist_candidates, key=lambda x: x["date"])
            threshold = _add_months(previous["date"], 6)

            if future.get(key):
                future_candidates = future[key]
                next_date = min(x["date"] for x in future_candidates)
                same_next = [x for x in future_candidates if x["date"] == next_date]
                comparison_date = next_date
                next_date_display = next_date
                determination_method = "依Current FCD判定"
                next_qty = sum(int(x.get("qty") or 0) for x in same_next)
                source_entries = same_next
            else:
                blank_candidates = future_blank_fcd[key]
                comparison_date = analysis_date
                next_date_display = "未排日期"
                determination_method = "Current FCD空白，依報表日期判定"
                next_qty = sum(int(x.get("qty") or 0) for x in blank_candidates)
                source_entries = blank_candidates
                stats["blank_fcd_fallback_models"] += 1

            current_models = sorted({x["current_model"] for x in source_entries})
            current_model = " | ".join(current_models)
            gap_days = (comparison_date - previous["date"]).days
            is_flagged = comparison_date > threshold
            stats["matched_model_keys"] += 1
            audit_rows.append({
                "Region": region, "Model Name": model_name, "Model Family": family,
                "PN": " | ".join(current_pns), "配對狀態": "MATCHED",
                "配對方式": match_type, "配對Key": match_key,
                "歷史候選機種": " | ".join(sorted({x["history_model"] for x in hist_candidates})),
                "最新Actual date": previous["date"], "Current FCD/判定日期": comparison_date,
                "6個月門檻日期": threshold, "是否超過6個月": "YES" if is_flagged else "NO",
                "原因": "已完成配對與日期判定",
                "Current FCD狀態": "有日期" if future.get(key) else "空白",
                "歷史來源Sheet": previous["source_sheet"],
            })
            if not is_flagged:
                continue
            stats["flagged_models"] += 1
            results.append({
                "Region": region, "Model Name": model_name, "Model Family": family,
                "PN": " | ".join(current_pns), "Current Model": current_model,
                "配對方式": match_type, "配對Key": match_key,
                "前次歷史機種": previous["history_model"],
                "前次出貨日期": previous["date"], "下次出貨日期": next_date_display,
                "判定基準日期": comparison_date, "6個月門檻日期": threshold,
                "間隔天數": gap_days, "間隔月數": _calendar_gap_text(previous["date"], comparison_date),
                "Next Shipment Qty": next_qty, "前次來源Sheet": previous["source_sheet"],
                "下次來源Sheet": source_entries[0]["source_sheet"], "Source File": source_entries[0]["source_file"],
                "判定方式": determination_method, "判定": ">6個月",
            })
            if logger:
                logger.info("SIX_MONTH_FLAGGED | region=%s | model_name=%s | match_type=%s | previous_actual=%s | comparison_date=%s | gap_days=%s", region, model_name, match_type, previous["date"], comparison_date, gap_days)

        stats["audit_rows"] = audit_rows
        stats["audit_total"] = len(audit_rows)
        stats["audit_review"] = sum(1 for r in audit_rows if r.get("配對狀態") == "REVIEW")
        stats["audit_no_history"] = sum(1 for r in audit_rows if r.get("配對狀態") == "NO_HISTORY")
        results.sort(key=lambda r: (r["Region"], r["Model Name"], r["判定基準日期"]))
        if logger:
            logger.info(
                "LONG_IDLE_HISTORY_SCAN_DONE | years=%s | sheets_found=%s | found_by_year=%s | "
                "missing_by_year=%s | valid_history_rows=%s | invalid_actual_rows=%s | flagged=%s",
                ",".join(str(y) for y in FINISHED_YEARS),
                stats["finished_sheets_found"],
                stats["finished_sheets_found_by_year"],
                stats["finished_sheets_missing_by_year"],
                stats["history_valid_actual_rows"],
                stats["invalid_actual_date_rows"],
                stats["flagged_models"],
            )
            logger.info("SIX_MONTH_ANALYSIS_DONE | stats=%s", stats)
        return results, stats
    finally:
        _safe_cleanup(temp_dir, logger)
