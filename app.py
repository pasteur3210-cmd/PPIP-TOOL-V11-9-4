from __future__ import annotations

from pathlib import Path
import tempfile
import streamlit as st

from collectors.backlog_reader import inspect_backlog_zip_sheets
from main import generate_report
from integrations.factory_notice_browser import launch_fn_login_browser, check_fn_session_browser, default_profile_dir

st.set_page_config(page_title="PPIP 生產排程產報", layout="wide")
st.title("PPIP 生產排程 DVT 報表產生器 - Integrated Logging Edition")

zip_file = st.file_uploader("上傳生產排程.zip", type=["zip"])
factory_mapping_file = st.file_uploader("上傳 Factory 對照表（factory_mapping.xlsx / csv，可選）", type=["xlsx", "xlsm", "xls", "csv"], help="欄位需包含 region, model_keyword, Factory。若不上傳，Factory會顯示Unknown。")
as_of_date = st.date_input("As-of Date / 報表基準日")
include_tbd = st.checkbox("TBD項目納入Risk List", value=True)

st.subheader("Factory Notice 更新（V11.5 Existing Edge Session）")
st.warning("⚠ 重要：Factory Notice 專用 Edge 必須保持開啟直到報表產生完成；若關閉 Edge，FN 查詢會顯示 BROWSER_NOT_RUNNING。")

if "fn_session_status" not in st.session_state:
    st.session_state.fn_session_status = "NOT_CHECKED"
if "fn_session_message" not in st.session_state:
    st.session_state.fn_session_message = ""

if st.button("開啟/登入 Factory Notice 專用 Edge"):
    try:
        info = launch_fn_login_browser()
        st.session_state.fn_session_status = "NOT_CHECKED"
        st.success(f"已啟動 FN 專用 Edge（狀態: {info['status']}，PID: {info.get('pid')}）。請完成 Web Notes 登入並保持此 Edge 開啟，再回 PPIP 執行登入狀態檢查。")
    except Exception as exc:
        st.error(f"無法開啟 FN 專用 Edge：{exc}")

if st.button("檢查 Factory Notice 登入狀態"):
    with st.spinner("正在檢查 Factory Notice Session，最多等待約 15 秒..."):
        info = check_fn_session_browser(profile_dir=default_profile_dir(), timeout_ms=15000)
    st.session_state.fn_session_status = info.get("status", "ERROR")
    st.session_state.fn_session_message = info.get("message", "")

fn_session_status = st.session_state.fn_session_status
if fn_session_status == "LOGIN_OK":
    st.success("✅ Factory Notice Session 有效，可以更新最新 FN。")
elif fn_session_status == "AUTH_REQUIRED":
    st.warning("⚠ Factory Notice 尚未登入或 Session 已過期。請重新開啟 FN 專用 Edge 登入。")
elif fn_session_status == "BROWSER_NOT_RUNNING":
    st.warning("⚠ 找不到正在執行的 FN 專用 Edge。請先按『開啟/登入 Factory Notice 專用 Edge』並保持視窗開啟。")
elif fn_session_status in ("SESSION_CHECK_TIMEOUT", "SERVER_UNAVAILABLE"):
    st.warning(f"⚠ Factory Notice Session 檢查失敗：{fn_session_status}。")
elif fn_session_status not in ("NOT_CHECKED", ""):
    st.warning(f"⚠ Factory Notice Session 狀態：{fn_session_status}")

if st.session_state.get("fn_session_message"):
    st.code(st.session_state.fn_session_message, language="text")

update_factory_notice = st.checkbox(
    "更新最新 Factory Notice",
    value=False,
    disabled=(fn_session_status != "LOGIN_OK"),
    help="只有 Session 檢查為 LOGIN_OK 時才可啟用。FN 查詢失敗不會中止 PPIP 主報表。",
)
st.caption(f"FN Browser Profile（僅本機）：{default_profile_dir()}")
st.caption("安全設計：不保存帳號密碼、不記錄 Cookie/Token；登入與 FN 查詢使用同一個正在執行的專用 Edge Session。專用 Profile 僅保存在本機且不可上傳 GitHub。")
st.caption("最新 FN 由 XML 的 Created Date 自動取最大日期，不依賴網頁目前的排序方式。")

st.subheader("資料統計範圍")
sheet_mode_label = st.radio(
    "Sheet讀取模式",
    options=["使用 First Sheet only（預設）", "手動勾選存在的 Sheet", "讀取全部 Sheet"],
    index=0,
    help="預設維持舊版邏輯：每個Excel只讀最左邊第一個Sheet。",
)
if sheet_mode_label.startswith("使用 First"):
    sheet_mode = "first"
elif sheet_mode_label.startswith("手動"):
    sheet_mode = "manual"
else:
    sheet_mode = "all"

st.subheader("綠色已出貨列處理")
exclude_green = st.checkbox("排除綠色列，不列入主報表", value=True)
st.caption("不論是否排除，綠色列都會另外整理到『已出貨_Shipped』Sheet，並寫入 Check_Log。")

selected_sheets: dict[str, list[str]] = {}
if zip_file and sheet_mode == "manual":
    st.info("請先確認要納入統計的 Sheet；未勾選的 Sheet 不會進入統計。")
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp) / "production_schedule.zip"
        temp.write_bytes(zip_file.getvalue())
        try:
            sheet_info = inspect_backlog_zip_sheets(temp)
        except Exception as exc:
            st.error(f"掃描 ZIP Sheet 失敗: {exc}")
            sheet_info = []
    for item in sheet_info:
        source_file = item["source_file"]
        sheets = item.get("sheets", [])
        default = sheets[:1]
        selected = st.multiselect(
            f"{source_file} / {item.get('region', 'UNKNOWN')}",
            options=sheets,
            default=default,
            key=f"sheet_select_{source_file}",
        )
        selected_sheets[source_file] = selected
elif sheet_mode == "first":
    st.info("目前設定：每個Excel只統計最左邊第一個Sheet。")
else:
    st.warning("目前設定：會統計每個Excel內所有有效Sheet，請確認不會把舊紀錄一起納入。")

if st.button("Preflight Check / Generate Report"):
    if not zip_file:
        st.error("請先上傳ZIP")
    elif sheet_mode == "manual" and not any(selected_sheets.values()):
        st.error("手動模式下，請至少勾選一個 Sheet")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp) / "production_schedule.zip"
            temp.write_bytes(zip_file.getvalue())
            factory_mapping_path = None
            if factory_mapping_file is not None:
                factory_mapping_path = Path(tmp) / factory_mapping_file.name
                factory_mapping_path.write_bytes(factory_mapping_file.getvalue())
            try:
                result = generate_report(
                    temp,
                    as_of_date=str(as_of_date),
                    include_tbd=include_tbd,
                    sheet_mode=sheet_mode,
                    selected_sheets=selected_sheets if sheet_mode == "manual" else None,
                    exclude_green=exclude_green,
                    factory_mapping_path=factory_mapping_path,
                    update_factory_notice=update_factory_notice,
                    fn_query_mode="browser",
                    fn_browser_profile_dir=str(default_profile_dir()),
                )
                st.success(f"報表已產出: {result['output']}")
                st.write("Run ID:", result["run_id"])
                st.caption("Runtime / Debug / Error / Test logs 已產生；可直接下載『完整執行紀錄 ZIP』。")
                for label, key in [
                    ("下載Excel報表", "output"),
                    ("下載Validation Log", "validation_log"),
                    ("下載完整執行紀錄 ZIP", "execution_log_bundle"),
                    ("下載Runtime Log", "runtime_log"),
                    ("下載Error Log", "error_log"),
                    ("下載Data Quality Log", "data_quality_log"),
                    ("下載Debug Record", "debug_log"),
                    ("下載Test Log", "test_log"),
                    ("下載Run Summary", "run_summary"),
                ]:
                    path = Path(result[key])
                    if path.exists():
                        st.download_button(label, path.read_bytes(), file_name=path.name)
            except Exception as exc:
                st.error(f"產報失敗: {exc}")
                st.warning("請下載 error log / runtime log 交給程式維護者追查。")
