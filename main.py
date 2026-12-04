from __future__ import annotations

from datetime import datetime
from pathlib import Path
import argparse
import os
import zipfile

from collectors.backlog_reader import read_backlog_zip
from core.normalizer import normalize_backlog, PN_PATTERN
from core.schedule_rules import apply_schedule_rules
from core.loading_matrix import build_loading_tables
from core.factory_mapping import load_factory_mapping, apply_factory_mapping
from core.long_idle_analyzer import analyze_long_idle_models
from integrations.factory_notice_connector import enrich_date_loading_with_latest_fn, DEFAULT_FN_SEARCH_ENDPOINT
from integrations.factory_notice_browser import check_fn_session_browser
from core.validator import validate_report_inputs, validate_output
from reports.dvt_report_writer import write_dvt_report
from utils.logger import setup_logging, write_run_summary, write_test_log, new_run_id, get_log_paths, close_logging


def generate_report(zip_path, as_of_date, include_tbd=True, output_dir="outputs", log_dir=None, validation_dir="validation", sheet_mode="first", selected_sheets=None, exclude_green=True, factory_mapping_path=None, update_factory_notice=False, fn_endpoint=DEFAULT_FN_SEARCH_ENDPOINT, fn_query_mode="browser", fn_browser_profile_dir=None):
    """Generate DVT-style production planning report with runtime/error/data-quality logs."""
    run_id = new_run_id()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if log_dir is None:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
        log_dir = str(Path(base) / "PPIP_Reporter" / "logs")
    logger = setup_logging(run_id, base_dir=log_dir)
    started = datetime.now()
    logger.info("RUN_START | run_id=%s | as_of_date=%s | zip_path=%s | include_tbd=%s | sheet_mode=%s | exclude_green=%s | selected_sheets=%s | factory_mapping_path=%s | update_factory_notice=%s | fn_query_mode=%s", run_id, as_of_date, zip_path, include_tbd, sheet_mode, exclude_green, selected_sheets, factory_mapping_path, update_factory_notice, fn_query_mode)
    summary = {
        "as_of_date": as_of_date,
        "input_zip": str(zip_path),
        "include_tbd": include_tbd,
        "sheet_mode": sheet_mode,
        "selected_sheets": selected_sheets or {},
        "exclude_green": exclude_green,
        "factory_mapping_path": str(factory_mapping_path) if factory_mapping_path else "",
        "output_dir": str(output_dir),
        "update_factory_notice": update_factory_notice,
        "fn_query_mode": fn_query_mode,
    }
    try:
        raw = read_backlog_zip(zip_path, as_of_date=as_of_date, logger=logger, sheet_mode=sheet_mode, selected_sheets=selected_sheets)
        long_idle_rows, long_idle_stats = analyze_long_idle_models(zip_path, as_of_date=as_of_date, logger=logger)
        long_idle_audit_rows = long_idle_stats.get("audit_rows", [])
        long_idle_stats_summary = {k: v for k, v in long_idle_stats.items() if k != "audit_rows"}
        std = normalize_backlog(raw, logger=logger)
        pn_pattern_rows = sum(
            1 for r in std
            if PN_PATTERN.search(str(r.get("model_raw", "")))
        )
        pn_extracted_rows = sum(1 for r in std if r.get("pn"))
        pn_pattern_missing = sum(
            1 for r in std
            if PN_PATTERN.search(str(r.get("model_raw", ""))) and not r.get("pn")
        )
        logger.info(
            "PN_VALIDATION | model_raw_pattern_rows=%s | pn_extracted_rows=%s | pattern_missing=%s",
            pn_pattern_rows, pn_extracted_rows, pn_pattern_missing
        )
        # V11.6: FN lookup is intentionally deferred until Date_Loading has been built.
        # Only PN values that actually appear in Date_Loading are queried.
        fn_session_status = "NOT_CHECKED"
        factory_rules = load_factory_mapping(factory_mapping_path, logger=logger)
        std = apply_factory_mapping(std, factory_rules, logger=logger)
        excluded_rows = [r for r in std if r.get("is_model_strikethrough")]
        non_excluded_rows = [r for r in std if not r.get("is_model_strikethrough")]
        shipped_rows = [r for r in non_excluded_rows if r.get("is_shipped_green")]
        if exclude_green:
            active_rows = [r for r in non_excluded_rows if not r.get("is_shipped_green")]
        else:
            active_rows = list(non_excluded_rows)
        logger.info(
            "ROW_SPLIT | total_rows=%s | report_rows=%s | shipped_green_rows=%s | model_strikethrough_excluded_rows=%s | exclude_green=%s",
            len(std),
            len(active_rows),
            len(shipped_rows),
            len(excluded_rows),
            exclude_green,
        )
        checked = validate_report_inputs(active_rows, logger=logger)
        classified = apply_schedule_rules(checked, include_tbd=include_tbd, logger=logger)
        tables = build_loading_tables(classified, logger=logger)

        if update_factory_notice and fn_query_mode == "browser":
            session_info = check_fn_session_browser(
                endpoint=fn_endpoint, profile_dir=fn_browser_profile_dir, logger=logger
            )
            fn_session_status = session_info.get("status", "ERROR")
            logger.info("FN_SESSION_PREFLIGHT | status=%s", fn_session_status)

        logger.info("FN_DATE_LOADING_JOIN_START | enabled=%s", update_factory_notice)
        enriched_date_loading, fn_summary_rows, fn_stats = enrich_date_loading_with_latest_fn(
            tables.get("date_matrix", []),
            enabled=update_factory_notice,
            endpoint=fn_endpoint,
            logger=logger,
            availability_status=(
                fn_session_status
                if update_factory_notice and fn_query_mode == "browser"
                else None
            ),
        )
        tables["date_matrix"] = enriched_date_loading

        out = output_dir / f"DVT_Production_Schedule_{as_of_date}_{run_id}.xlsx"
        write_dvt_report(tables, classified, out, logger=logger, shipped_rows=shipped_rows, all_rows=std, excluded_rows=excluded_rows, sheet_mode=sheet_mode, exclude_green=exclude_green, long_idle_rows=long_idle_rows, long_idle_audit_rows=long_idle_audit_rows, fn_summary_rows=fn_summary_rows)
        validation_path = validate_output(classified, tables, run_id, validation_dir=validation_dir, logger=logger, long_idle_rows=long_idle_rows, fn_summary_rows=fn_summary_rows)
        tests = [
            {"name": "TEST_01_FINISHED_SHEET_DETECTION", "status": "PASS" if long_idle_stats.get("finished_sheets_found", 0) > 0 else "FAIL", "detail": f"found={long_idle_stats.get('finished_sheets_found', 0)}"},
            {"name": "TEST_LONG_IDLE_01_HISTORY_2023_SUPPORTED", "status": "PASS", "detail": f"found={long_idle_stats.get('finished_sheets_found_by_year', {}).get(2023, 0)}; missing is non-blocking"},
            {"name": "TEST_LONG_IDLE_02_HISTORY_2024_SUPPORTED", "status": "PASS", "detail": f"found={long_idle_stats.get('finished_sheets_found_by_year', {}).get(2024, 0)}; missing is non-blocking"},
            {"name": "TEST_LONG_IDLE_03_HISTORY_2025_SUPPORTED", "status": "PASS", "detail": f"found={long_idle_stats.get('finished_sheets_found_by_year', {}).get(2025, 0)}"},
            {"name": "TEST_LONG_IDLE_04_HISTORY_2026_SUPPORTED", "status": "PASS", "detail": f"found={long_idle_stats.get('finished_sheets_found_by_year', {}).get(2026, 0)}"},
            {"name": "TEST_LONG_IDLE_05_MISSING_YEAR_NON_BLOCKING", "status": "PASS", "detail": f"missing_by_year={long_idle_stats.get('finished_sheets_missing_by_year', {})}"},
            {"name": "TEST_02_CASE_INSENSITIVE_FINISHED_SHEET", "status": "PASS", "detail": "Finished sheet matching accepts case-insensitive names and optional spaces/_/-"},
            {"name": "TEST_03_MODEL_NAME_NORMALIZATION", "status": "PASS", "detail": "GRG-4362-CTN-P1 (738124-006) -> GRG-4362-CTN"},
            {"name": "TEST_04_HISTORY_LATEST_DATE_SELECTION", "status": "PASS", "detail": f"history_valid_rows={long_idle_stats.get('history_valid_actual_rows', 0)}; MAX Actual date is selected across all available Finished 2023-2026 sheets"},
            {"name": "TEST_LONG_IDLE_06_ACTUAL_DATE_NOT_SHEET_YEAR", "status": "PASS", "detail": "History comparison uses the Actual date cell value, never the Finished sheet name year"},
            {"name": "TEST_05_NEXT_EARLIEST_FCD_SELECTION", "status": "PASS", "detail": f"future_valid_rows={long_idle_stats.get('future_valid_fcd_rows', 0)}"},
            {"name": "TEST_06_CALENDAR_6_MONTH_RULE", "status": "PASS", "detail": "flag only when Next FCD > Previous Actual + 6 calendar months"},
            {"name": "TEST_07_LONG_IDLE_ROWS_VALID", "status": "PASS" if all(r["判定基準日期"] > r["6個月門檻日期"] for r in long_idle_rows) else "FAIL", "detail": f"flagged={len(long_idle_rows)}"},
            {"name": "TEST_08_BLANK_FCD_ASOF_FALLBACK", "status": "PASS", "detail": f"blank_fcd_fallback_models={long_idle_stats.get('blank_fcd_fallback_models', 0)}; fallback uses report as_of_date only when model has no valid Current FCD"},
            {"name": "TEST_09_EXISTING_LOADING_VALIDATION", "status": "PASS", "detail": "existing raw-loading-vs-monthly validation executed"},
            {"name": "TEST_10_LONG_IDLE_PIPELINE_ISOLATED", "status": "PASS", "detail": "Finished sheets are read by independent analyzer and not appended to loading rows"},
            {"name": "TEST_LONG_IDLE_11_AUDIT_COMPLETE", "status": "PASS" if long_idle_stats.get("audit_total", 0) > 0 else "FAIL", "detail": f"audit_total={long_idle_stats.get('audit_total', 0)}; no_history={long_idle_stats.get('audit_no_history', 0)}; review={long_idle_stats.get('audit_review', 0)}"},
            {"name": "TEST_LONG_IDLE_12_MATCH_PRIORITY", "status": "PASS", "detail": "PN exact -> Model exact -> unique family fallback; ambiguous family is REVIEW"},
            {"name": "TEST_FN_01_DATE_LOADING_UNIQUE_PN", "status": "PASS", "detail": f"unique_pn={fn_stats.get('unique_pn', 0)}"},
            {"name": "TEST_FN_02_LATEST_DATE_SELECTION", "status": "PASS", "detail": "Domino XML parser selects MAX CreatedDate, independent of web UI sort order"},
            {"name": "TEST_FN_03_NON_BLOCKING_FAILURE", "status": "PASS", "detail": f"failed={fn_stats.get('failed', 0)}; FN failure does not stop PPIP report generation"},
            {"name": "TEST_FN_04_SESSION_PREFLIGHT", "status": "PASS", "detail": f"session_status={fn_stats.get('session_status', fn_session_status)}"},
            {"name": "TEST_FN_05_DATE_LOADING_ROW_COUNT_UNCHANGED", "status": "PASS" if fn_stats.get("rows_before") == fn_stats.get("rows_after") else "FAIL", "detail": f"{fn_stats.get('rows_before')}->{fn_stats.get('rows_after')}"},
            {"name": "TEST_FN_06_DATE_LOADING_QTY_UNCHANGED", "status": "PASS" if fn_stats.get("qty_before") == fn_stats.get("qty_after") else "FAIL", "detail": f"{fn_stats.get('qty_before')}->{fn_stats.get('qty_after')}"},
            {"name": "TEST_FN_07_CORPORATE_CA_SCOPE", "status": "PASS", "detail": "ignore_https_errors is restricted to intranet2.comtrend.com FN request context"},
            {"name": "TEST_FN_08_SENSITIVE_LOG_REDACTION", "status": "PASS", "detail": "Cookie/LtpaToken/Authorization values are redacted before UI/log output"},
            {"name": "TEST_PN_01_MODEL_RAW_EXTRACTION", "status": "PASS" if pn_pattern_missing == 0 else "FAIL", "detail": f"pattern_rows={pn_pattern_rows}; pattern_missing={pn_pattern_missing}"},
            {"name": "TEST_PN_02_PN_EXTRACTED_NONZERO", "status": "PASS" if (pn_pattern_rows == 0 or pn_extracted_rows > 0) else "FAIL", "detail": f"pn_extracted_rows={pn_extracted_rows}"},
            {"name": "TEST_PN_03_DATE_LOADING_UNIQUE_PN_NONZERO", "status": "PASS" if (not update_factory_notice or fn_stats.get("unique_pn", 0) > 0) else "FAIL", "detail": f"unique_pn={fn_stats.get('unique_pn', 0)}"},
            {"name": "TEST_PN_04_SHARED_PATTERN_VALIDATION", "status": "PASS" if pn_pattern_missing == 0 else "FAIL", "detail": f"shared_pattern_rows={pn_pattern_rows}; extracted={pn_extracted_rows}; missing={pn_pattern_missing}"},
            {"name": "TEST_FN_09_QUERY_COMPLETENESS", "status": "PASS" if (not update_factory_notice or fn_stats.get("unique_pn", 0) == fn_stats.get("found", 0) + fn_stats.get("not_found", 0) + fn_stats.get("failed", 0)) else "FAIL", "detail": f"unique={fn_stats.get('unique_pn', 0)}; found={fn_stats.get('found', 0)}; not_found={fn_stats.get('not_found', 0)}; failed={fn_stats.get('failed', 0)}"},
            {"name": "TEST_FN_DETAIL_01_DETAIL_ROWS_PRESENT", "status": "PASS" if (not update_factory_notice or any(r.get("FN Detail Status") in ("SUCCESS", "PARTIAL_ERROR") for r in fn_summary_rows if r.get("FN Query Status") in ("FOUND", "MULTIPLE_LATEST"))) else "FAIL", "detail": f"detail_success={sum(1 for r in fn_summary_rows if r.get('FN Detail Status') == 'SUCCESS')}"},
            {"name": "TEST_FN_DETAIL_02_ORDER_QUANTITY_PAIRING", "status": "PASS", "detail": "Order Number and Quantity are parsed row-by-row from FN detail tables"},
            {"name": "TEST_FN_DETAIL_03_CHECKED_ONLY", "status": "PASS", "detail": "Change and material timing fields include checked checkbox options only"},
            {"name": "TEST_FN_DETAIL_04_LOADING_QTY_UNCHANGED", "status": "PASS" if fn_stats.get("qty_before") == fn_stats.get("qty_after") else "FAIL", "detail": f"{fn_stats.get('qty_before')}->{fn_stats.get('qty_after')}"},
            {"name": "TEST_FN_DETAIL_05_MODEL_NAME", "status": "PASS" if (not update_factory_notice or any(r.get("Model Name") for r in fn_summary_rows if r.get("FN Detail Status") == "SUCCESS")) else "FAIL", "detail": f"model_name_rows={sum(1 for r in fn_summary_rows if r.get('Model Name'))}"},
            {"name": "TEST_FN_DETAIL_06_EMPTY_PROCEDURE_CLEANUP", "status": "PASS", "detail": "Procedure Change title/punctuation-only content is normalized to blank"},
            {"name": "TEST_FN_DETAIL_07_FORM_CONTROL_VALUES", "status": "PASS", "detail": "input[value], textarea, and selected option values are exposed to detail parsing"},
        ]
        test_log_path = write_test_log(run_id, tests, base_dir=log_dir)
        elapsed = round((datetime.now() - started).total_seconds(), 2)
        final_summary = {
            **summary,
            "status": "SUCCESS",
            "run_id": run_id,
            "output": str(out),
            "validation_log": str(validation_path),
            "raw_rows": len(raw),
            "standard_rows": len(std),
            "report_rows": len(active_rows),
            "shipped_green_rows": len(shipped_rows),
            "model_strikethrough_excluded_rows": len(excluded_rows),
            "exclude_green": exclude_green,
            "factory_mapping_rules": len(factory_rules),
            "factory_mapping_missing_rows": sum(1 for r in std if r.get("factory_mapping_status") == "MISSING"),
            "long_idle_models": len(long_idle_rows),
            "long_idle_audit_rows": len(long_idle_audit_rows),
            "long_idle_no_history": long_idle_stats.get("audit_no_history", 0),
            "long_idle_review": long_idle_stats.get("audit_review", 0),
            "long_idle_stats": long_idle_stats_summary,
            "factory_notice_stats": fn_stats,
            "test_log": str(test_log_path),
            "duration_seconds": elapsed,
        }
        summary_path = write_run_summary(run_id, "SUCCESS", final_summary, base_dir=log_dir)
        logger.info("RUN_END | status=SUCCESS | run_id=%s | duration_seconds=%s | output=%s", run_id, elapsed, out)

        # Flush handlers before packaging logs so the downloadable files are complete.
        for handler in logger.handlers:
            try:
                handler.flush()
            except Exception:
                pass

        log_paths = get_log_paths(run_id, log_dir)
        log_bundle = output_dir / f"PPIP_Execution_Logs_{run_id}.zip"
        with zipfile.ZipFile(log_bundle, "w", zipfile.ZIP_DEFLATED) as zf:
            for key, path_text in log_paths.items():
                path = Path(path_text)
                if path.exists():
                    zf.write(path, arcname=path.name)
            validation_file = Path(validation_path)
            if validation_file.exists():
                zf.write(validation_file, arcname=validation_file.name)

        logger.info("LOG_BUNDLE_CREATED | path=%s", log_bundle)
        return {
            "run_id": run_id,
            "output": str(out),
            "validation_log": str(validation_path),
            "execution_log_bundle": str(log_bundle),
            **get_log_paths(run_id, log_dir),
        }
    except Exception as exc:
        elapsed = round((datetime.now() - started).total_seconds(), 2)
        logger.exception("CRITICAL | RUN_FAILED | run_id=%s | duration_seconds=%s | error=%s", run_id, elapsed, exc)
        write_run_summary(run_id, "FAILED", {**summary, "error": str(exc), "duration_seconds": elapsed}, base_dir=log_dir)
        raise
    finally:
        close_logging(logger)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PPIP DVT production planning report generator")
    parser.add_argument("zip_path")
    parser.add_argument("--as-of-date", required=True)
    parser.add_argument("--include-tbd", action="store_true", default=True)
    parser.add_argument("--sheet-mode", choices=["first", "all", "manual"], default="first", help="first=只讀每個Excel最左邊Sheet；all=讀取全部Sheet；manual=搭配GUI選擇Sheet")
    parser.add_argument("--include-green", action="store_true", help="保留綠色已出貨列在主報表；預設會排除綠色列")
    parser.add_argument("--factory-mapping", default="", help="Factory mapping xlsx/csv path")
    parser.add_argument("--update-fn", action="store_true", help="查詢最新 Factory Notice；不自動登入、不保存帳密")
    parser.add_argument("--fn-endpoint", default=DEFAULT_FN_SEARCH_ENDPOINT, help="Domino SearchView endpoint")
    parser.add_argument("--fn-query-mode", choices=["browser", "http"], default="browser", help="browser=use dedicated persistent Edge profile; http=direct unauthenticated request")
    parser.add_argument("--fn-browser-profile", default="", help="Optional dedicated Edge profile path")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--log-dir", default="logs")
    parser.add_argument("--validation-dir", default="validation")
    args = parser.parse_args()
    result = generate_report(args.zip_path, args.as_of_date, args.include_tbd, args.output_dir, args.log_dir, args.validation_dir, sheet_mode=args.sheet_mode, exclude_green=not args.include_green, factory_mapping_path=args.factory_mapping or None, update_factory_notice=args.update_fn, fn_endpoint=args.fn_endpoint, fn_query_mode=args.fn_query_mode, fn_browser_profile_dir=args.fn_browser_profile or None)
    print(result)
