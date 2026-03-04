from __future__ import annotations

import re
from datetime import datetime
from typing import Any


def to_string(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def normalize_amount_krw(value: Any) -> str:
    text = to_string(value)
    if not text:
        return ""
    text = text.upper().replace("KRW", "").replace("원", "")
    text = text.replace(",", "").replace(" ", "")
    if text.endswith("K"):
        base = float(text[:-1])
        return str(int(base * 1000))
    number = re.sub(r"[^0-9.-]", "", text)
    if number in {"", "-", "."}:
        return ""
    return str(int(float(number)))


def normalize_phone_e164_kr(value: Any) -> str:
    text = re.sub(r"[^0-9+]", "", to_string(value))
    if not text:
        return ""
    if text.startswith("+82"):
        local = text[3:]
        if local.startswith("0"):
            local = local[1:]
        return f"+82{local}"
    if text.startswith("82"):
        local = text[2:]
        if local.startswith("0"):
            local = local[1:]
        return f"+82{local}"
    if text.startswith("0"):
        return f"+82{text[1:]}"
    return f"+82{text}"


def normalize_birth_date(value: Any, input_formats: list[str] | None = None) -> str:
    text = to_string(value)
    if not text:
        return ""
    formats = input_formats or ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d", "%y%m%d"]
    for fmt in formats:
        try:
            dt = datetime.strptime(text, fmt)
            if fmt == "%y%m%d" and dt.year > datetime.now().year:
                dt = dt.replace(year=dt.year - 100)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 8:
        try:
            dt = datetime.strptime(digits, "%Y%m%d")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return ""
    return ""


TRANSFORM_REGISTRY = {
    "birth_date": normalize_birth_date,
    "phone_e164": normalize_phone_e164_kr,
    "amount_krw": normalize_amount_krw,
    "string": to_string,
}


def apply_transform(transform_type: str, value: Any, params: dict[str, Any] | None = None) -> str:
    fn = TRANSFORM_REGISTRY.get(transform_type, to_string)
    params = params or {}
    if fn is normalize_birth_date:
        return fn(value, input_formats=params.get("input_formats"))
    return fn(value)
