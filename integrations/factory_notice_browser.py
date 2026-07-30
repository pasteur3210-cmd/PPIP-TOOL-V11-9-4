from __future__ import annotations

from pathlib import Path
import logging
import os
import subprocess
import re
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen
from urllib.error import URLError

from playwright.sync_api import sync_playwright, Error as PlaywrightError

from integrations.factory_notice_connector import (
    DEFAULT_FN_DATABASE,
    DEFAULT_FN_SEARCH_ENDPOINT,
    DEFAULT_FN_VIEW,
    FactoryNoticeResult,
    normalize_pn,
    parse_search_view_xml,
    sanitize_sensitive_text,
    parse_factory_notice_detail_html,
)

DEFAULT_FN_LOGIN_URL = "https://intranet2.comtrend.com/web/FN.nsf/vByNo?OpenView"
SESSION_CHECK_QUERY = "__PPIP_SESSION_CHECK__"
DEFAULT_REMOTE_DEBUG_PORT = 9223


def default_profile_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "PPIP_Reporter" / "fn_browser_profile"


def default_log_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "PPIP_Reporter" / "logs"


def resolve_edge_executable() -> Path:
    candidates = []
    for env_name in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env_name)
        if base:
            candidates.append(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("找不到 Microsoft Edge (msedge.exe)。請確認此電腦已安裝 Microsoft Edge。")


def _cdp_url(remote_debug_port: int = DEFAULT_REMOTE_DEBUG_PORT) -> str:
    return f"http://127.0.0.1:{remote_debug_port}"


def _is_debug_port_ready(remote_debug_port: int = DEFAULT_REMOTE_DEBUG_PORT, timeout: float = 1.0) -> bool:
    try:
        with urlopen(f"{_cdp_url(remote_debug_port)}/json/version", timeout=timeout) as response:
            return response.status == 200
    except Exception:
        return False


def launch_fn_login_browser(
    *,
    login_url: str = DEFAULT_FN_LOGIN_URL,
    profile_dir: str | Path | None = None,
    edge_executable: str | Path | None = None,
    remote_debug_port: int = DEFAULT_REMOTE_DEBUG_PORT,
    logger: logging.Logger | None = None,
) -> dict:
    """Launch one dedicated Edge instance and keep it open for login + FN query.

    V11.5: manual login and automated FN query use the SAME running Edge session.
    The function is non-blocking and does not store account/password in PPIP.
    """
    profile = Path(profile_dir) if profile_dir else default_profile_dir()
    profile.mkdir(parents=True, exist_ok=True)

    if _is_debug_port_ready(remote_debug_port):
        if logger:
            logger.info("FN_EDGE_ALREADY_RUNNING | cdp=%s | profile=%s", _cdp_url(remote_debug_port), profile)
        return {
            "profile_dir": str(profile),
            "status": "ALREADY_RUNNING",
            "pid": None,
            "remote_debug_port": remote_debug_port,
            "cdp_url": _cdp_url(remote_debug_port),
        }

    edge = Path(edge_executable) if edge_executable else resolve_edge_executable()
    command = [
        str(edge),
        f"--user-data-dir={profile}",
        f"--remote-debugging-port={remote_debug_port}",
        "--remote-debugging-address=127.0.0.1",
        "--start-maximized",
        "--new-window",
        login_url,
    ]

    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)

    if logger:
        logger.info(
            "FN_LOGIN_BROWSER_REQUEST | profile=%s | login_url=%s | remote_debug_port=%s",
            profile, login_url, remote_debug_port
        )
        logger.debug("FN_LOGIN_BROWSER_COMMAND | edge=%s | profile=%s | cdp=%s", edge, profile, _cdp_url(remote_debug_port))

    process = subprocess.Popen(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=(os.name != "nt"),
    )

    if logger:
        logger.info("FN_LOGIN_BROWSER_STARTED | pid=%s | profile=%s | cdp=%s", process.pid, profile, _cdp_url(remote_debug_port))
        logger.info("FN_LOGIN_BROWSER_RETURNED | non_blocking=true")

    return {
        "profile_dir": str(profile),
        "status": "STARTED",
        "pid": process.pid,
        "remote_debug_port": remote_debug_port,
        "cdp_url": _cdp_url(remote_debug_port),
    }


def _looks_like_login_html(content_type: str, body: str) -> bool:
    lowered = (body or "")[:12000].lower()
    return (
        "text/html" in (content_type or "").lower()
        and (
            "please identify yourself" in lowered
            or "password" in lowered
            or "sign in" in lowered
            or "names.nsf" in lowered
            or "login" in lowered
        )
    )


def classify_session_response(status_code: int, content_type: str, body: str) -> str:
    if status_code in (401, 403) or _looks_like_login_html(content_type, body):
        return "AUTH_REQUIRED"
    body_head = (body or "").lstrip()[:300].lower()
    if "<viewentries" in body_head or "<?xml" in body_head:
        return "LOGIN_OK"
    if status_code >= 500:
        return "SERVER_UNAVAILABLE"
    return "UNEXPECTED_RESPONSE"


def _validate_fn_endpoint(endpoint: str) -> None:
    """HTTPS bypass is allowed only for the approved corporate FN host."""
    parsed = urlparse(endpoint)
    if parsed.scheme.lower() != "https" or parsed.hostname != "intranet2.comtrend.com":
        raise ValueError(
            "Factory Notice HTTPS ignore policy is restricted to "
            "https://intranet2.comtrend.com only."
        )


def _map_browser_error(exc: Exception) -> str:
    if isinstance(exc, DominoEncodingError):
        return "ENCODING_ERROR"
    text = str(exc).lower()
    if "unable to verify the first certificate" in text or "certificate" in text and "verify" in text:
        return "SSL_ERROR"
    if any(x in text for x in ("connection refused", "connect econnrefused", "failed to connect", "websocket error")):
        return "BROWSER_NOT_RUNNING"
    if "timeout" in text:
        return "QUERY_TIMEOUT"
    return "BROWSER_ERROR"


def _open_existing_edge_request_session(
    *,
    endpoint: str,
    remote_debug_port: int,
    timeout_ms: int,
    logger: logging.Logger | None = None,
):
    """Attach once to the running authenticated Edge and create one FN-only API context.

    The API context inherits cookies/storage from the same Edge session and sets
    ignore_https_errors=True only after endpoint host validation.
    """
    _validate_fn_endpoint(endpoint)
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(_cdp_url(remote_debug_port), timeout=timeout_ms)
        if not browser.contexts:
            raise RuntimeError("已連線 Edge，但找不到可用的 Browser Context。")
        browser_context = browser.contexts[0]
        storage_state = browser_context.storage_state()
        api_request = pw.request.new_context(
            storage_state=storage_state,
            ignore_https_errors=True,
            extra_http_headers={
                "Accept": "application/xml,text/xml,*/*",
            },
        )
        if logger:
            cookie_count = len(storage_state.get("cookies", []))
            auth_cookie_present = any(
                str(c.get("name", "")).lower() in ("ltpatoken", "ltpatoken2")
                for c in storage_state.get("cookies", [])
            )
            logger.info(
                "FN_REQUEST_CONTEXT_CREATED | host=intranet2.comtrend.com | "
                "ignore_https_errors=true | cookie_count=%s | auth_cookie_present=%s",
                cookie_count, auth_cookie_present
            )
        return pw, browser, browser_context, api_request
    except Exception:
        try:
            pw.stop()
        except Exception:
            pass
        raise


def _close_existing_edge_request_session(pw, api_request) -> None:
    try:
        if api_request is not None:
            api_request.dispose()
    finally:
        if pw is not None:
            try:
                pw.stop()
            except Exception:
                pass



class DominoEncodingError(UnicodeError):
    """Raised when a Domino HTTP response cannot be decoded safely."""


def _charset_from_content_type(content_type: str) -> str:
    match = re.search(r"charset\s*=\s*[\"']?([^;\"'\s]+)", content_type or "", flags=re.I)
    return match.group(1).strip() if match else ""


def _charset_from_xml_declaration(raw: bytes) -> str:
    # XML encoding declaration is ASCII-compatible by definition.
    head = raw[:300]
    match = re.search(br"<\?xml[^>]+encoding=[\"']([^\"']+)[\"']", head, flags=re.I)
    if not match:
        return ""
    try:
        return match.group(1).decode("ascii", errors="strict").strip()
    except Exception:
        return ""


def decode_domino_response(raw: bytes, content_type: str = "") -> tuple[str, str, str]:
    """Decode Domino SearchView response bytes.

    Priority:
    1. HTTP Content-Type charset
    2. XML declaration encoding
    3. UTF-8-SIG / UTF-8
    4. CP950
    5. Big5

    Returns: (decoded_text, encoding_used, encoding_source)
    """
    if raw is None:
        return "", "utf-8", "empty"
    if not isinstance(raw, (bytes, bytearray)):
        raise DominoEncodingError(f"Unexpected response body type: {type(raw).__name__}")

    raw_bytes = bytes(raw)
    candidates: list[tuple[str, str]] = []

    http_charset = _charset_from_content_type(content_type)
    if http_charset:
        candidates.append((http_charset, "http_content_type"))

    xml_charset = _charset_from_xml_declaration(raw_bytes)
    if xml_charset:
        candidates.append((xml_charset, "xml_declaration"))

    candidates.extend([
        ("utf-8-sig", "fallback"),
        ("utf-8", "fallback"),
        ("cp950", "fallback"),
        ("big5", "fallback"),
    ])

    seen = set()
    errors = []
    for encoding, source in candidates:
        key = encoding.lower().replace("_", "-")
        if key in seen:
            continue
        seen.add(key)
        try:
            return raw_bytes.decode(encoding, errors="strict"), encoding, source
        except (UnicodeDecodeError, LookupError) as exc:
            errors.append(f"{encoding}: {exc}")

    raise DominoEncodingError(
        "Unable to decode Domino response using declared/fallback encodings. "
        + " | ".join(errors[-5:])
    )


def _request_search_view(api_request, *, endpoint: str, database: str, view: str, query: str, count: int, timeout_ms: int):
    params = {"db": database, "vw": view, "query": query, "count": str(count), "start": "1"}
    url = f"{endpoint}&{urlencode(params)}"
    response = api_request.get(url, timeout=timeout_ms)
    content_type = response.headers.get("content-type", "")
    raw_body = response.body()
    body, encoding, encoding_source = decode_domino_response(raw_body, content_type)
    return response.status, content_type, body, encoding, encoding_source, len(raw_body)


def check_fn_session_browser(
    *,
    endpoint: str = DEFAULT_FN_SEARCH_ENDPOINT,
    database: str = DEFAULT_FN_DATABASE,
    view: str = DEFAULT_FN_VIEW,
    timeout_ms: int = 15000,
    profile_dir: str | Path | None = None,
    remote_debug_port: int = DEFAULT_REMOTE_DEBUG_PORT,
    logger: logging.Logger | None = None,
) -> dict:
    if logger:
        logger.info("FN_SESSION_CHECK_START | cdp=%s | timeout_ms=%s", _cdp_url(remote_debug_port), timeout_ms)

    if not _is_debug_port_ready(remote_debug_port):
        message = "找不到正在執行的 Factory Notice 專用 Edge。請先開啟專用 Edge、完成登入並保持視窗開啟。"
        return {"status": "BROWSER_NOT_RUNNING", "message": message, "cdp_url": _cdp_url(remote_debug_port)}

    pw = api_request = None
    try:
        pw, _, _, api_request = _open_existing_edge_request_session(
            endpoint=endpoint, remote_debug_port=remote_debug_port, timeout_ms=timeout_ms, logger=logger
        )
        status_code, content_type, body, encoding, encoding_source, response_bytes = _request_search_view(
            api_request,
            endpoint=endpoint,
            database=database,
            view=view,
            query=SESSION_CHECK_QUERY,
            count=1,
            timeout_ms=timeout_ms,
        )
        status = classify_session_response(status_code, content_type, body)
        if logger:
            logger.info(
                "FN_RESPONSE_DECODE | query=SESSION_CHECK | encoding=%s | encoding_source=%s | response_bytes=%s",
                encoding, encoding_source, response_bytes
            )
            logger.info(
                "FN_SESSION_CHECK_DONE | status=%s | http_status=%s | content_type=%s",
                status, status_code, content_type
            )
        return {
            "status": status,
            "http_status": status_code,
            "content_type": content_type,
            "message": "",
        }
    except Exception as exc:
        status = _map_browser_error(exc)
        safe = sanitize_sensitive_text(exc)
        if logger:
            logger.error("FN_SESSION_CHECK_FAIL | status=%s | error=%s", status, safe)
        return {"status": status, "message": safe, "cdp_url": _cdp_url(remote_debug_port)}
    finally:
        _close_existing_edge_request_session(pw, api_request)



def _request_document_html(api_request, url: str, timeout_ms: int):
    response = api_request.get(url, timeout=timeout_ms)
    content_type = response.headers.get("content-type", "")
    raw_body = response.body()
    body, encoding, encoding_source = decode_domino_response(raw_body, content_type)
    return response.status, content_type, body, encoding, encoding_source, len(raw_body)


def _merge_detail_into_result(result: FactoryNoticeResult, detail_blocks: list[dict], detail_status: str) -> FactoryNoticeResult:
    def join_field(key: str) -> str:
        non_empty = []
        for block in detail_blocks:
            value = str(block.get(key, "") or "").strip()
            if not value:
                continue
            if len(detail_blocks) > 1:
                fn = str(block.get("FN", "") or "").strip()
                value = f"【{fn}】\n{value}" if fn else value
            non_empty.append(value)
        return "\n\n".join(non_empty)

    return FactoryNoticeResult(
        pn=result.pn,
        latest_fn=result.latest_fn,
        latest_fn_date=result.latest_fn_date,
        query_status=result.query_status,
        matched_count=result.matched_count,
        message=result.message,
        latest_fn_urls=result.latest_fn_urls,
        model_name=join_field("Model Name"),
        order_numbers=join_field("工單單號"),
        production_quantities=join_field("生產數量"),
        change_reason_notes=join_field("變更原因及注意事項"),
        checked_changes=join_field("變更事項"),
        procedure_change=join_field("作業方式變更"),
        material_change_timing=join_field("用料變更導入時間"),
        detail_status=detail_status,
    )


def query_latest_factory_notices_browser(
    pns,
    *,
    endpoint: str = DEFAULT_FN_SEARCH_ENDPOINT,
    database: str = DEFAULT_FN_DATABASE,
    view: str = DEFAULT_FN_VIEW,
    count: int = 100,
    timeout_ms: int = 10000,
    remote_debug_port: int = DEFAULT_REMOTE_DEBUG_PORT,
    logger: logging.Logger | None = None,
) -> dict[str, FactoryNoticeResult]:
    """Query all unique PN values using one Edge/CDP connection and one API request context."""
    normalized = sorted({normalize_pn(pn) for pn in pns} - {""})
    results: dict[str, FactoryNoticeResult] = {}
    detail_cache: dict[str, dict] = {}
    if not normalized:
        return results
    if not _is_debug_port_ready(remote_debug_port):
        return {
            pn: FactoryNoticeResult(pn=pn, query_status="BROWSER_NOT_RUNNING", message="Factory Notice 專用 Edge 未執行。")
            for pn in normalized
        }

    pw = api_request = None
    try:
        pw, _, _, api_request = _open_existing_edge_request_session(
            endpoint=endpoint, remote_debug_port=remote_debug_port, timeout_ms=timeout_ms, logger=logger
        )
        if logger:
            logger.info("FN_BATCH_QUERY_START | unique_pn=%s", len(normalized))
        for pn in normalized:
            try:
                if logger:
                    logger.info("FN_QUERY_START | pn=%s", pn)
                status_code, content_type, body, encoding, encoding_source, response_bytes = _request_search_view(
                    api_request,
                    endpoint=endpoint,
                    database=database,
                    view=view,
                    query=pn,
                    count=count,
                    timeout_ms=timeout_ms,
                )
                if logger:
                    logger.info(
                        "FN_RESPONSE_DECODE | pn=%s | encoding=%s | encoding_source=%s | response_bytes=%s",
                        pn, encoding, encoding_source, response_bytes
                    )
                availability = classify_session_response(status_code, content_type, body)
                if availability != "LOGIN_OK":
                    results[pn] = FactoryNoticeResult(
                        pn=pn,
                        query_status=availability,
                        message="Factory Notice session/server unavailable."
                    )
                    continue
                result = parse_search_view_xml(body, pn=pn)

                detail_blocks = []
                detail_status = "NOT_APPLICABLE"
                if result.query_status in ("FOUND", "MULTIPLE_LATEST"):
                    fn_numbers = [x.strip() for x in result.latest_fn.split(";") if x.strip()]
                    urls = [x.strip() for x in result.latest_fn_urls.split(";") if x.strip()]
                    if urls:
                        detail_status = "SUCCESS"
                        for i, url in enumerate(urls):
                            fn_no = fn_numbers[i] if i < len(fn_numbers) else ""
                            if url in detail_cache:
                                detail = detail_cache[url]
                                if logger:
                                    logger.info("FN_DETAIL_CACHE_HIT | pn=%s | fn=%s | url=%s", pn, fn_no, url)
                            else:
                                try:
                                    if logger:
                                        logger.info("FN_DETAIL_FETCH_START | pn=%s | fn=%s | url=%s", pn, fn_no, url)
                                    d_status, d_content_type, d_body, d_encoding, d_source, d_bytes = _request_document_html(
                                        api_request, url, timeout_ms
                                    )
                                    if d_status >= 400:
                                        raise RuntimeError(f"FN detail HTTP {d_status}")
                                    detail = parse_factory_notice_detail_html(d_body, fn_no=fn_no)
                                    detail_cache[url] = detail
                                    if logger:
                                        logger.info(
                                            "FN_DETAIL_FETCH_DONE | pn=%s | fn=%s | encoding=%s | encoding_source=%s | response_bytes=%s",
                                            pn, fn_no, d_encoding, d_source, d_bytes
                                        )
                                        logger.debug(
                                            "FN_DETAIL_PARSED | pn=%s | fn=%s | orders=%s | quantities=%s | checked_changes=%s | timing=%s",
                                            pn, fn_no, detail.get("工單單號", ""), detail.get("生產數量", ""),
                                            detail.get("變更事項", ""), detail.get("用料變更導入時間", "")
                                        )
                                except Exception as detail_exc:
                                    detail_status = "PARTIAL_ERROR" if detail_blocks else "DETAIL_ERROR"
                                    if logger:
                                        logger.error(
                                            "FN_DETAIL_PARSE_ERROR | pn=%s | fn=%s | error=%s",
                                            pn, fn_no, sanitize_sensitive_text(detail_exc)
                                        )
                                    continue
                            detail_blocks.append(detail)
                    else:
                        detail_status = "NO_DOCUMENT_URL"
                        if logger:
                            logger.warning(
                                "FN_DETAIL_SKIPPED | pn=%s | latest_fn=%s | reason=NO_DOCUMENT_URL",
                                pn, result.latest_fn
                            )

                result = _merge_detail_into_result(result, detail_blocks, detail_status)
                results[pn] = result
                if logger:
                    logger.info(
                        "FN_QUERY_DONE | pn=%s | status=%s | latest_fn=%s | latest_fn_date=%s | matched_count=%s | detail_status=%s",
                        pn, result.query_status, result.latest_fn, result.latest_fn_date,
                        result.matched_count, result.detail_status
                    )
            except Exception as exc:
                status = _map_browser_error(exc)
                safe = sanitize_sensitive_text(exc)
                results[pn] = FactoryNoticeResult(pn=pn, query_status=status, message=safe)
                if logger:
                    logger.error("FN_QUERY_FAIL | pn=%s | status=%s | error=%s", pn, status, safe)
        if logger:
            logger.info("FN_BATCH_QUERY_DONE | unique_pn=%s", len(normalized))
        return results
    finally:
        _close_existing_edge_request_session(pw, api_request)


def query_latest_factory_notice_browser(
    pn: str,
    **kwargs,
) -> FactoryNoticeResult:
    """Compatibility wrapper for single-PN callers."""
    normalized = normalize_pn(pn)
    if not normalized:
        return FactoryNoticeResult(pn="", query_status="INVALID_PN")
    results = query_latest_factory_notices_browser([normalized], **kwargs)
    return results.get(normalized, FactoryNoticeResult(pn=normalized, query_status="NOT_FOUND"))
