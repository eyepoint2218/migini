from __future__ import annotations

import re
from datetime import datetime
from typing import Any


def regex_validator(value: str, pattern: str) -> tuple[bool, str | None]:
    if re.match(pattern, value or ""):
        return True, None
    return False, f"regex_mismatch:{pattern}"


def date_validator(value: str) -> tuple[bool, str | None]:
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True, None
    except ValueError:
        return False, "invalid_date"


def amount_validator(value: str, min_value: int = 0, max_value: int = 10_000_000_000) -> tuple[bool, str | None]:
    if not value:
        return False, "empty_amount"
    try:
        val = int(value)
    except ValueError:
        return False, "invalid_number"
    if val < min_value or val > max_value:
        return False, "outlier_amount"
    return True, None


VALIDATOR_REGISTRY = {
    "regex": regex_validator,
    "date": date_validator,
    "amount_krw": amount_validator,
}


def apply_validator(validate_type: str, value: Any, params: dict[str, Any] | None = None) -> tuple[bool, str | None]:
    params = params or {}
    fn = VALIDATOR_REGISTRY.get(validate_type)
    if not fn:
        return True, None
    if validate_type == "regex":
        return fn(str(value), params.get("pattern", ".*"))
    if validate_type == "amount_krw":
        return fn(str(value), int(params.get("min", 0)), int(params.get("max", 10_000_000_000)))
    return fn(str(value))
