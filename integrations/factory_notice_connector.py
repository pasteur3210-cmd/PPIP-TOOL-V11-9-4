from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
import re
from typing import Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

DEFAULT_FN_SEARCH_ENDPOINT = "https://intranet2.comtrend.com/ExtND3B4.nsf/extnd/3x/SearchView?OpenAgent"
DEFAULT_FN_DATABASE = "/web/FN.nsf"
DEFAULT_FN_VIEW = "vByNo"

PN_PATTERN = re.compile(r"\b\d{6}-\d{3}\b")


@dataclass(frozen=True)
class FactoryNoticeResult:
    pn: str
    latest_fn: str = ""
    latest_fn_date: str = ""
    query_status: str = "NOT_QUERIED"
    matched_count: int = 0
    message: str = ""
    latest_fn_urls: str = ""
    model_name: str = ""
    order_numbers: str = ""
    production_quantities: str = ""
    change_reason_notes: str = ""
    checked_changes: str = ""
    procedure_change: str = ""
    material_change_timing: str = ""
    detail_status: str = "NOT_QUERIED"


def normalize_pn(value: object) -> str:
    text = "" if value is None else str(value).strip().upper()
    match = PN_PATTERN.search(text)
    return match.group(0) if match else ""


def extract_pn_from_model(model: object) -> str:
    return normalize_pn(model)


def _parse_domino_datetime(text: str) -> datetime | None:
    text = (text or "").strip()
    for fmt in ("%Y%m%dT%H%M%S", "%Y%m%dT%H%M%S,%f", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    return None


def _build_fn_document_url(unid: str) -> str:
    unid = (unid or "").strip()
    if not unid:
        return ""
    return f"https://intranet2.comtrend.com/web/FN.nsf/vByNo/{unid}?OpenDocument"


def parse_search_view_xml(xml_text: str, pn: str = "") -> FactoryNoticeResult:
    """Parse Domino SearchView XML and select newest FN(s), retaining document UNID URLs."""
    cleaned = xml_text or ""
    start = cleaned.find("<viewentries")
    if start >= 0:
        cleaned = cleaned[start:]
    try:
        root = ET.fromstring(cleaned)
    except ET.ParseError as exc:
        return FactoryNoticeResult(pn=pn, query_status="INVALID_XML", message=str(exc))

    candidates: list[tuple[datetime, str, str]] = []
    for entry in root.findall(".//viewentry"):
        fn_no = ""
        created = None
        unid = (
            entry.attrib.get("unid")
            or entry.attrib.get("UNID")
            or entry.attrib.get("universalid")
            or ""
        )
        for data in entry.findall("entrydata"):
            col = data.attrib.get("columnnumber", "")
            if col == "0":
                node = data.find("text")
                fn_no = (node.text or "").strip() if node is not None else ""
            elif col == "5":
                node = data.find("datetime")
                if node is not None:
                    created = _parse_domino_datetime(node.text or "")
        if fn_no and created:
            candidates.append((created, fn_no, _build_fn_document_url(unid)))

    if not candidates:
        return FactoryNoticeResult(pn=pn, query_status="NOT_FOUND", matched_count=0)

    newest_date = max(created for created, _, _ in candidates)
    newest = sorted(
        {(fn_no, url) for created, fn_no, url in candidates if created == newest_date},
        key=lambda x: x[0],
    )
    newest_fns = [fn for fn, _ in newest]
    newest_urls = [url for _, url in newest if url]
    status = "FOUND" if len(newest_fns) == 1 else "MULTIPLE_LATEST"
    return FactoryNoticeResult(
        pn=pn,
        latest_fn="; ".join(newest_fns),
        latest_fn_date=newest_date.strftime("%Y/%m/%d"),
        query_status=status,
        matched_count=len(candidates),
        latest_fn_urls="; ".join(newest_urls),
    )


CHANGE_OPTIONS = [
    "取消工單",
    "成品/半成品料號變更",
    "生產數變更",
    "替代料變更",
    "ECR/ECO用料變更",
    "業務/客戶需求單次出貨變更",
]

TIMING_OPTIONS = [
    "本工單產品全數變更",
    "本工單產品部分變更",
    "舊料用完後切替",
    "已生產數量不變更.由未生產數量開始變更",
    "已生產數量不變更。由未生產數量開始變更",
]



def _prepare_form_text_soup(soup: BeautifulSoup) -> BeautifulSoup:
    """Clone Domino HTML and replace form controls with their values for text parsing."""
    clone = BeautifulSoup(str(soup), "html.parser")

    for tag in clone.find_all("input"):
        input_type = str(tag.get("type", "")).lower()
        if input_type in ("checkbox", "radio"):
            continue
        if input_type in ("submit", "button", "hidden"):
            tag.decompose()
            continue
        value = str(tag.get("value", "") or "").strip()
        if value:
            tag.replace_with(clone.new_string(value))
        else:
            tag.decompose()

    for tag in clone.find_all("textarea"):
        value = tag.get_text(" ", strip=True)
        if value:
            tag.replace_with(clone.new_string(value))
        else:
            tag.decompose()

    for select in clone.find_all("select"):
        selected = select.find("option", selected=True)
        if selected is None:
            selected = select.find("option")
        value = selected.get_text(" ", strip=True) if selected is not None else ""
        if value and value != "--Choose--":
            select.replace_with(clone.new_string(value))
        else:
            select.decompose()

    return clone


def _control_value(container) -> str:
    for control in container.find_all(["input", "textarea", "select"]):
        if control.name == "input":
            input_type = str(control.get("type", "")).lower()
            if input_type in ("checkbox", "radio", "submit", "button", "hidden"):
                continue
            value = str(control.get("value", "") or "").strip()
        elif control.name == "textarea":
            value = control.get_text(" ", strip=True)
        else:
            option = control.find("option", selected=True) or control.find("option")
            value = option.get_text(" ", strip=True) if option is not None else ""
            if value == "--Choose--":
                value = ""
        if value:
            return value
    return ""


def _extract_model_name(soup: BeautifulSoup) -> str:
    labels = ("Model Name", "機種名稱")
    for cell in soup.find_all(["td", "th"]):
        cell_text = " ".join(cell.stripped_strings)
        if not any(label.lower() in cell_text.lower() for label in labels):
            continue
        row = cell.find_parent("tr")
        if row is None:
            continue
        cells = row.find_all(["td", "th"], recursive=False) or row.find_all(["td", "th"])
        try:
            pos = cells.index(cell)
        except ValueError:
            pos = -1
        if pos >= 0:
            for next_cell in cells[pos + 1:]:
                value = _control_value(next_cell)
                if value:
                    return value
                visible = " ".join(next_cell.stripped_strings).strip()
                if visible and not any(label.lower() in visible.lower() for label in labels):
                    return visible

    enriched = _prepare_form_text_soup(soup)
    lines = _clean_lines(enriched.get_text("\n", strip=True))
    for i, line in enumerate(lines):
        if any(label.lower() in line.lower() for label in labels):
            for candidate in lines[i + 1:i + 5]:
                if candidate and not any(label.lower() in candidate.lower() for label in labels):
                    return candidate
    return ""


def _clean_lines(text: str) -> list[str]:
    lines = []
    for line in (text or "").replace("\r", "\n").split("\n"):
        value = re.sub(r"\\s+", " ", line).strip()
        if value:
            lines.append(value)
    return lines


def _section_text(lines: list[str], starts: tuple[str, ...], ends: tuple[str, ...]) -> str:
    start_idx = -1
    for i, line in enumerate(lines):
        if any(token.lower() in line.lower() for token in starts):
            start_idx = i
            break
    if start_idx < 0:
        return ""
    end_idx = len(lines)
    for i in range(start_idx + 1, len(lines)):
        if any(token.lower() in lines[i].lower() for token in ends):
            end_idx = i
            break
    content = lines[start_idx + 1:end_idx]
    return "\n".join(content).strip()


def _checked_option_texts(soup: BeautifulSoup, options: list[str]) -> list[str]:
    found = []
    for checkbox in soup.find_all("input"):
        input_type = str(checkbox.get("type", "")).lower()
        if input_type != "checkbox" or not checkbox.has_attr("checked"):
            continue
        context = ""
        for parent_name in ("label", "td", "tr"):
            parent = checkbox.find_parent(parent_name)
            if parent is not None:
                context = " ".join(parent.stripped_strings)
                if context:
                    break
        if not context:
            context = " ".join(checkbox.parent.stripped_strings) if checkbox.parent else ""
        for option in options:
            if option in context and option not in found:
                # Preserve nearby ECR number when relevant.
                if option == "ECR/ECO用料變更":
                    m = re.search(r"ECR[-\s]?No\.?:?\s*([A-Za-z0-9-]+)|\b(ECR-\d+)\b", context, re.I)
                    ecr = next((g for g in (m.groups() if m else []) if g), "") if m else ""
                    found.append(f"{option}（{ecr}）" if ecr else option)
                else:
                    found.append(option)
    return found


def parse_factory_notice_detail_html(html_text: str, fn_no: str = "") -> dict:
    """Parse selected operational fields from a Factory Notice OpenDocument HTML page."""
    soup = BeautifulSoup(html_text or "", "html.parser")
    form_text_soup = _prepare_form_text_soup(soup)
    full_text = form_text_soup.get_text("\n", strip=True)
    lines = _clean_lines(full_text)
    model_name = _extract_model_name(soup)

    # Order number / quantity: pair values row-by-row whenever possible.
    order_numbers: list[str] = []
    quantities: list[str] = []

    for tr in soup.find_all("tr"):
        values = []
        for control in tr.find_all("input"):
            input_type = str(control.get("type", "")).lower()
            if input_type in ("checkbox", "radio", "submit", "button", "hidden"):
                continue
            value = str(control.get("value", "") or "").strip()
            if value:
                values.append(value)

        row_clone = _prepare_form_text_soup(BeautifulSoup(str(tr), "html.parser"))
        row_text = " ".join(row_clone.stripped_strings)
        search_text = " ".join(values + [row_text])

        order_match = re.search(r"PO#\s*\d+", search_text, re.I)
        if not order_match:
            continue

        order = re.sub(r"\s+", " ", order_match.group(0)).strip()
        qty = ""

        # Prefer explicit numeric form values in the same row.
        for value in reversed(values):
            if re.fullmatch(r"[\d,]+", value):
                qty = value.replace(",", "")
                break

        # Fallback to visible text after the PO number.
        if not qty:
            tail = search_text[order_match.end():]
            qty_candidates = re.findall(r"(?<![-\d])\d{1,9}(?:,\d{3})*(?![-\d])", tail)
            if qty_candidates:
                qty = qty_candidates[-1].replace(",", "")

        if order not in order_numbers:
            order_numbers.append(order)
            quantities.append(qty)

    reason = _section_text(
        lines,
        ("變更原因及注意事項", "The reasons for the change and important notes"),
        ("變更事項", "The changes"),
    )

    procedure = _section_text(
        lines,
        ("作業方式變更", "Procedure Change"),
        ("生產用料變更明細", "Production Material Change Details"),
    )
    procedure = re.sub(r"作業方式變更", "", procedure, flags=re.I)
    procedure = re.sub(r"Procedure\s*Change", "", procedure, flags=re.I)
    procedure = re.sub(r"^[\s:：;；\-_/]+|[\s:：;；\-_/]+$", "", procedure).strip()
    if not procedure or len(re.sub(r"[^A-Za-z0-9\u4e00-\u9fff]+", "", procedure)) < 3:
        procedure = ""

    checked_changes = _checked_option_texts(soup, CHANGE_OPTIONS)
    checked_timing = _checked_option_texts(soup, TIMING_OPTIONS)

    # Add immediate explanatory text beneath checked material timing when present.
    timing_detail = _section_text(
        lines,
        ("用料變更導入時間", "Material Change Implementation Timing"),
        ("退料明細", "Return Material Details"),
    )
    timing_lines = _clean_lines(timing_detail)
    timing_out = list(checked_timing)

    for line in timing_lines:
        if any(opt in line for opt in TIMING_OPTIONS):
            continue
        if line.startswith("□") or line.startswith("☐"):
            continue
        if line and line not in timing_out:
            if (
                "PAK" in line
                or "Part Location" in line
                or "零件位置" in line
                or "變更" in line
                or re.search(r"\b\d{6}-\d{3}\b", line)
            ):
                timing_out.append(line)

    return {
        "FN": fn_no,
        "Model Name": model_name,
        "工單單號": "\n".join(order_numbers),
        "生產數量": "\n".join(quantities),
        "變更原因及注意事項": reason,
        "變更事項": "\n".join(checked_changes),
        "作業方式變更": procedure,
        "用料變更導入時間": "\n".join(timing_out),
    }


def _looks_like_login_page(content_type: str, body: str) -> bool:
    lowered = body[:5000].lower()
    return (
        "text/html" in content_type.lower()
        and ("password" in lowered or "login" in lowered or "names.nsf" in lowered)
    )



def sanitize_sensitive_text(value: object) -> str:
    """Redact authentication material before any error reaches logs/UI."""
    text = "" if value is None else str(value)
    text = re.sub(r"(?im)^(\s*[-–]?\s*cookie\s*:).*$", r"\1 [REDACTED]", text)
    text = re.sub(r"(?i)(LtpaToken(?:2)?=)[^;\s]+", r"\1[REDACTED]", text)
    text = re.sub(r"(?i)(Authorization\s*:\s*)[^\r\n]+", r"\1[REDACTED]", text)
    text = re.sub(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/=-]+", r"\1[REDACTED]", text)
    return text


def query_latest_factory_notice(
    pn: str,
    *,
    endpoint: str = DEFAULT_FN_SEARCH_ENDPOINT,
    database: str = DEFAULT_FN_DATABASE,
    view: str = DEFAULT_FN_VIEW,
    count: int = 100,
    timeout: int = 12,
    logger: logging.Logger | None = None,
) -> FactoryNoticeResult:
    """Query the Domino SearchView agent without storing credentials.

    This intentionally does not perform automatic login and does not persist passwords,
    cookies or tokens. If the server requires a browser-only authenticated session, the
    result is AUTH_REQUIRED and the PPIP report continues normally.
    """
    pn = normalize_pn(pn)
    if not pn:
        return FactoryNoticeResult(pn="", query_status="INVALID_PN")

    params = {
        "db": database,
        "vw": view,
        "query": pn,
        "count": str(count),
        "start": "1",
    }
    url = f"{endpoint}&{urlencode(params)}"
    if logger:
        logger.info("FN_QUERY_START | pn=%s", pn)
        logger.debug("FN_QUERY_URL | pn=%s | endpoint=%s | db=%s | view=%s", pn, endpoint, database, view)

    req = Request(url, headers={"User-Agent": "PPIP-Reporter/11.0", "Accept": "application/xml,text/xml,*/*"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "")
            body = resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        status = "AUTH_REQUIRED" if exc.code in (401, 403) else "HTTP_ERROR"
        if logger:
            logger.warning("FN_QUERY_FAIL | pn=%s | status=%s | http_code=%s", pn, status, exc.code)
        return FactoryNoticeResult(pn=pn, query_status=status, message=f"HTTP {exc.code}")
    except URLError as exc:
        if logger:
            logger.warning("FN_QUERY_FAIL | pn=%s | status=CONNECTION_FAILED | error=%s", pn, exc)
        return FactoryNoticeResult(pn=pn, query_status="CONNECTION_FAILED", message=str(exc.reason))
    except Exception as exc:
        if logger:
            logger.exception("FN_QUERY_FAIL | pn=%s | status=ERROR | error=%s", pn, exc)
        return FactoryNoticeResult(pn=pn, query_status="ERROR", message=str(exc))

    if _looks_like_login_page(content_type, body):
        if logger:
            logger.warning("FN_QUERY_AUTH_REQUIRED | pn=%s | returned_html_login_page=true", pn)
        return FactoryNoticeResult(pn=pn, query_status="AUTH_REQUIRED", message="Domino login session required")

    result = parse_search_view_xml(body, pn=pn)
    if logger:
        logger.info(
            "FN_QUERY_DONE | pn=%s | status=%s | latest_fn=%s | latest_fn_date=%s | matched_count=%s",
            pn,
            result.query_status,
            result.latest_fn,
            result.latest_fn_date,
            result.matched_count,
        )
    return result


def enrich_rows_with_latest_fn(
    rows: list[dict],
    *,
    enabled: bool,
    endpoint: str = DEFAULT_FN_SEARCH_ENDPOINT,
    timeout: int = 12,
    logger: logging.Logger | None = None,
    query_mode: str = "http",
    browser_profile_dir: str | None = None,
    availability_status: str | None = None,
) -> tuple[list[dict], list[dict], dict]:
    """Enrich rows by unique PN and return a one-row-per-PN summary."""
    if not enabled:
        for row in rows:
            row.setdefault("pn", normalize_pn(row.get("pn") or row.get("model_raw")))
            row["latest_fn"] = ""
            row["latest_fn_date"] = ""
            row["fn_query_status"] = "DISABLED"
        return rows, [], {"enabled": False, "unique_pn": 0, "found": 0, "not_found": 0, "failed": 0}

    pn_values = sorted({normalize_pn(r.get("pn") or r.get("model_raw")) for r in rows} - {""})

    # V11.4 preflight guard: do not waste time querying every PN when the browser
    # profile session is not ready. Keep the main PPIP report running and expose
    # the exact FN availability status in the report instead.
    if availability_status and availability_status != "LOGIN_OK":
        for row in rows:
            pn = normalize_pn(row.get("pn") or row.get("model_raw"))
            row["pn"] = pn
            row["latest_fn"] = ""
            row["latest_fn_date"] = ""
            row["fn_query_status"] = availability_status if pn else "NO_PN"
        summary_rows = [{
            "PN": pn,
            "Latest FN": "",
            "Latest FN Date": "",
            "FN Query Status": availability_status,
            "Matched FN Count": 0,
        } for pn in pn_values]
        stats = {
            "enabled": True,
            "unique_pn": len(pn_values),
            "found": 0,
            "not_found": 0,
            "failed": len(pn_values),
            "session_status": availability_status,
        }
        if logger:
            logger.warning("FN_SYNC_SKIPPED | session_status=%s | unique_pn=%s", availability_status, len(pn_values))
        return rows, summary_rows, stats

    results: dict[str, FactoryNoticeResult] = {}
    if logger:
        logger.info("FN_SYNC_START | unique_pn=%s", len(pn_values))

    for pn in pn_values:
        if query_mode == "browser":
            from integrations.factory_notice_browser import query_latest_factory_notice_browser
            results[pn] = query_latest_factory_notice_browser(
                pn, endpoint=endpoint, profile_dir=browser_profile_dir, logger=logger
            )
        else:
            results[pn] = query_latest_factory_notice(pn, endpoint=endpoint, timeout=timeout, logger=logger)

    summary_rows: list[dict] = []
    for pn in pn_values:
        r = results[pn]
        summary_rows.append({
            "PN": pn,
            "Latest FN": r.latest_fn,
            "Latest FN Date": r.latest_fn_date,
            "FN Query Status": r.query_status,
            "Matched FN Count": r.matched_count,
        })

    for row in rows:
        pn = normalize_pn(row.get("pn") or row.get("model_raw"))
        row["pn"] = pn
        result = results.get(pn)
        if result:
            row["latest_fn"] = result.latest_fn
            row["latest_fn_date"] = result.latest_fn_date
            row["fn_query_status"] = result.query_status
        else:
            row["latest_fn"] = ""
            row["latest_fn_date"] = ""
            row["fn_query_status"] = "NO_PN"

    found = sum(1 for r in results.values() if r.query_status == "FOUND")
    not_found = sum(1 for r in results.values() if r.query_status == "NOT_FOUND")
    failed = len(results) - found - not_found
    stats = {"enabled": True, "unique_pn": len(pn_values), "found": found, "not_found": not_found, "failed": failed}
    if logger:
        logger.info("FN_SYNC_DONE | unique_pn=%s | found=%s | not_found=%s | failed=%s", len(pn_values), found, not_found, failed)
    return rows, summary_rows, stats


def enrich_date_loading_with_latest_fn(
    date_loading,
    *,
    enabled: bool,
    endpoint: str = DEFAULT_FN_SEARCH_ENDPOINT,
    logger: logging.Logger | None = None,
    availability_status: str | None = None,
):
    """Enrich Date_Loading rows only, using one result per normalized PN.

    Returns: enriched_dataframe, one-row-per-PN summary, stats.
    This is intentionally a LEFT JOIN equivalent: row count and Loading total
    must remain unchanged.
    """
    import pandas as pd

    df = date_loading.copy() if isinstance(date_loading, pd.DataFrame) else pd.DataFrame(date_loading)
    if df.empty:
        return df, [], {"enabled": enabled, "unique_pn": 0, "found": 0, "not_found": 0, "failed": 0}

    if "pn" not in df.columns:
        df["pn"] = ""
    df["pn"] = df["pn"].apply(normalize_pn)

    before_rows = len(df)
    before_qty = int(pd.to_numeric(df.get("Loading 總數量", 0), errors="coerce").fillna(0).sum())
    pn_values = sorted(set(df["pn"]) - {""})

    if not enabled:
        df["Latest FN"] = ""
        df["Latest FN Date"] = ""
        df["FN Query Status"] = "DISABLED"
        return df, [], {
            "enabled": False, "unique_pn": len(pn_values), "found": 0, "not_found": 0,
            "failed": 0, "rows_before": before_rows, "rows_after": len(df),
            "qty_before": before_qty, "qty_after": before_qty,
        }

    if availability_status and availability_status != "LOGIN_OK":
        result_map = {
            pn: FactoryNoticeResult(pn=pn, query_status=availability_status)
            for pn in pn_values
        }
    else:
        from integrations.factory_notice_browser import query_latest_factory_notices_browser
        result_map = query_latest_factory_notices_browser(
            pn_values, endpoint=endpoint, logger=logger
        )

    summary_rows = []
    for pn in pn_values:
        result = result_map.get(pn, FactoryNoticeResult(pn=pn, query_status="NOT_FOUND"))
        summary_rows.append({
            "PN": pn,
            "Latest FN": result.latest_fn,
            "Latest FN Date": result.latest_fn_date,
            "FN Query Status": result.query_status,
            "Matched FN Count": result.matched_count,
            "Model Name": result.model_name,
            "工單單號": result.order_numbers,
            "生產數量": result.production_quantities,
            "變更原因及注意事項": result.change_reason_notes,
            "變更事項": result.checked_changes,
            "作業方式變更": result.procedure_change,
            "用料變更導入時間": result.material_change_timing,
            "FN Detail Status": result.detail_status,
        })

    def value_for(pn, field, default=""):
        result = result_map.get(pn)
        return getattr(result, field, default) if result else default

    df["Latest FN"] = df["pn"].apply(lambda pn: value_for(pn, "latest_fn", ""))
    df["Latest FN Date"] = df["pn"].apply(lambda pn: value_for(pn, "latest_fn_date", ""))
    df["FN Query Status"] = df["pn"].apply(
        lambda pn: value_for(pn, "query_status", "NO_PN") if pn else "NO_PN"
    )

    after_rows = len(df)
    after_qty = int(pd.to_numeric(df.get("Loading 總數量", 0), errors="coerce").fillna(0).sum())
    if logger:
        logger.info(
            "FN_DATE_LOADING_JOIN_DONE | rows_before=%s | rows_after=%s | qty_before=%s | qty_after=%s",
            before_rows, after_rows, before_qty, after_qty
        )
    if before_rows != after_rows or before_qty != after_qty:
        raise RuntimeError(
            f"FN Date_Loading validation failed: rows {before_rows}->{after_rows}, "
            f"qty {before_qty}->{after_qty}"
        )

    found = sum(1 for r in result_map.values() if r.query_status in ("FOUND", "MULTIPLE_LATEST"))
    not_found = sum(1 for r in result_map.values() if r.query_status == "NOT_FOUND")
    failed = len(result_map) - found - not_found
    stats = {
        "enabled": True,
        "unique_pn": len(pn_values),
        "found": found,
        "not_found": not_found,
        "failed": failed,
        "multiple_latest": sum(1 for r in result_map.values() if r.query_status == "MULTIPLE_LATEST"),
        "rows_before": before_rows,
        "rows_after": after_rows,
        "qty_before": before_qty,
        "qty_after": after_qty,
        "session_status": availability_status or "LOGIN_OK",
    }
    return df, summary_rows, stats
