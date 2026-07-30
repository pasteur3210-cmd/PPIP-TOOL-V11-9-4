from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any
import pandas as pd

PN_PATTERN = re.compile(r"(?<!\d)(\d{6}-\d{3})(?!\d)")

FIELD_CANDIDATES = {
    "model_raw": ["Model", "model", "Model Name"],
    "pn": ["PN", "P/N", "Part Number", "Part No.", "Part No", "part_number"],
    "customer": ["Customer", "customer", "Customer Name"],
    "order_qty": ["Q'ty of order", "Qty of order", "Order Qty", "order_qty"],
    "shipment_qty": ["Q'ty of shipment", "Qty of shipment", "Shipment Qty", "shipment_qty"],
    "sor_request_fcd": ["SOR request FCD", "SOR Request FCD", "sor_request_fcd"],
    "current_fcd": ["Current FCD", "current_fcd", "FCD"],
    "actual_date": ["Actual date", "Actual Date", "actual_date"],
    "remark": ["remark", "Remark", "Remark ", "Abnormal Record", "Abnormal record"],
    "freight_term": ["Freight Term", "freight_term"],
}


def _first_value(row: dict[str, Any], candidates: list[str]) -> Any:
    for key in candidates:
        if key in row and pd.notna(row[key]):
            return row[key]
    # tolerate trimmed key mismatch
    normalized = {str(k).strip(): v for k, v in row.items()}
    for key in candidates:
        if key.strip() in normalized and pd.notna(normalized[key.strip()]):
            return normalized[key.strip()]
    return None


def _to_qty(value: Any, logger: logging.Logger | None, row_id: int, field: str) -> int:
    if value is None or (isinstance(value, float) and pd.isna(value)) or str(value).strip() == "":
        return 0
    try:
        if isinstance(value, str):
            cleaned = value.replace(",", "").strip()
            if cleaned.upper() in ["TBD", "NA", "N/A", "-"]:
                return 0
            return int(float(cleaned))
        return int(float(value))
    except Exception:
        if logger:
            logger.error("ERROR | QTY_PARSE_ERROR | row=%s | field=%s | value=%r", row_id, field, value)
        return 0


def _to_date(value: Any, logger: logging.Logger | None, row_id: int, field: str):
    if value is None or (isinstance(value, float) and pd.isna(value)) or str(value).strip() == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    if text.upper() in ["TBD", "NA", "N/A", "-"]:
        if logger:
            logger.warning("DATA_QUALITY | DATE_TBD | row=%s | field=%s | value=%s", row_id, field, text)
        return "TBD"
    try:
        return pd.to_datetime(value).date()
    except Exception:
        if logger:
            logger.warning("DATA_QUALITY | INVALID_DATE | row=%s | field=%s | value=%r", row_id, field, value)
        return text


def _normalize_model(model: Any) -> tuple[str, str]:
    raw = "" if model is None else str(model).strip()
    text = re.sub(r"\s+", " ", raw)
    # preserve raw, but normalize grouping key by removing trailing parenthetical notes.
    normalized = re.sub(r"\s*\([^)]*\)\s*$", "", text).strip()
    return raw, normalized or raw



def _normalize_pn(value: Any) -> str:
    """Return canonical xxxxxx-xxx PN from a source field."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    match = PN_PATTERN.search(str(value).strip())
    return match.group(1) if match else ""


def _resolve_pn(raw_pn: Any, model_raw: str) -> tuple[str, str]:
    """PN priority: explicit PN column first, then fallback to model_raw."""
    explicit = _normalize_pn(raw_pn)
    if explicit:
        return explicit, "SOURCE_PN"
    from_model = _normalize_pn(model_raw)
    if from_model:
        return from_model, "MODEL_RAW"
    return "", "MISSING"

def normalize_backlog(raw_rows: list[dict], logger: logging.Logger | None = None) -> list[dict]:
    std: list[dict] = []
    for idx, row in enumerate(raw_rows, start=1):
        model_raw_value = _first_value(row, FIELD_CANDIDATES["model_raw"])
        model_raw, model_normalized = _normalize_model(model_raw_value)
        order_qty = _to_qty(_first_value(row, FIELD_CANDIDATES["order_qty"]), logger, idx, "order_qty")
        shipment_qty = _to_qty(_first_value(row, FIELD_CANDIDATES["shipment_qty"]), logger, idx, "shipment_qty")
        current_fcd = _to_date(_first_value(row, FIELD_CANDIDATES["current_fcd"]), logger, idx, "current_fcd")
        sor_request_fcd = _to_date(_first_value(row, FIELD_CANDIDATES["sor_request_fcd"]), logger, idx, "sor_request_fcd")
        remark = _first_value(row, FIELD_CANDIDATES["remark"])
        pn_value = _first_value(row, FIELD_CANDIDATES["pn"])
        pn, pn_source = _resolve_pn(pn_value, model_raw)
        record = {
            "row_id": idx,
            "region": row.get("region", "UNKNOWN"),
            "source_file": row.get("__source_file", ""),
            "sheet_name": row.get("__sheet_name", ""),
            "customer": _first_value(row, FIELD_CANDIDATES["customer"]) or "",
            "model_raw": model_raw,
            "model_normalized": model_normalized,
            "pn": pn,
            "pn_source": pn_source,
            "order_qty": order_qty,
            "shipment_qty": shipment_qty,
            "sor_request_fcd": sor_request_fcd,
            "current_fcd": current_fcd,
            "actual_date": _to_date(_first_value(row, FIELD_CANDIDATES["actual_date"]), logger, idx, "actual_date"),
            "remark": "" if remark is None else str(remark).strip(),
            "freight_term": _first_value(row, FIELD_CANDIDATES["freight_term"]) or "",
            "is_shipped_green": bool(row.get("__is_shipped", False)),
            "is_model_strikethrough": bool(row.get("__is_strikethrough", False)),
            "excluded_reason": "Model strikethrough" if bool(row.get("__is_strikethrough", False)) else "",
            "excel_row": row.get("__excel_row", ""),
            "green_cells": row.get("__green_cells", 0),
            "green_checked_cells": row.get("__green_checked_cells", 0),
            "strikethrough_checked_column": row.get("__strikethrough_checked_column", ""),
        }
        if not model_normalized and logger:
            logger.warning("DATA_QUALITY | MISSING_MODEL | row=%s | source=%s", idx, record["source_file"])
        if logger:
            if pn_source == "MODEL_RAW":
                logger.info(
                    "PN_EXTRACTED_FROM_MODEL_RAW | row=%s | model_raw=%s | pn=%s",
                    idx, model_raw, pn
                )
                logger.debug(
                    "PN_RESOLUTION | row=%s | raw_pn=%r | model_raw=%r | normalized_pn=%s | pn_source=%s",
                    idx, pn_value, model_raw, pn, pn_source
                )
            elif pn_source == "SOURCE_PN":
                logger.debug(
                    "PN_RESOLUTION | row=%s | raw_pn=%r | model_raw=%r | normalized_pn=%s | pn_source=%s",
                    idx, pn_value, model_raw, pn, pn_source
                )
            else:
                logger.warning(
                    "DATA_QUALITY | PN_MISSING | row=%s | model_raw=%s | source=%s",
                    idx, model_raw, record["source_file"]
                )
        std.append(record)
    if logger:
        total_qty = sum(r["shipment_qty"] for r in std)
        pn_pattern_rows = sum(1 for r in std if PN_PATTERN.search(str(r.get("model_raw", ""))))
        pn_extracted_rows = sum(1 for r in std if r.get("pn"))
        pn_from_model_rows = sum(1 for r in std if r.get("pn_source") == "MODEL_RAW")
        pn_missing_rows = sum(1 for r in std if not r.get("pn"))
        logger.info(
            "PN_EXTRACTION_DONE | model_raw_pattern_rows=%s | pn_extracted_rows=%s | "
            "pn_from_model_rows=%s | pn_missing_rows=%s",
            pn_pattern_rows, pn_extracted_rows, pn_from_model_rows, pn_missing_rows
        )
        logger.info("NORMALIZE_DONE | rows=%s | total_shipment_qty=%s", len(std), total_qty)
    return std
