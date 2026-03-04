from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from app.normalizer.scoring import compute_rule_score, normalized_confidence
from app.normalizer.transforms import apply_transform
from app.normalizer.validators import apply_validator


@dataclass
class QueueItem:
    row_idx: int
    field_name: str
    reason: str
    raw_value: str
    cleaned_value: str
    candidates: list[str]
    fail_reason: str | None
    recommended_value: str | None


def _match_score(raw: str, match: dict[str, Any]) -> float:
    if not match:
        return 0.6
    match_type = match.get("type", "contains")
    pattern = str(match.get("pattern", "")).lower()
    text = str(raw).lower()
    if match_type == "regex":
        import re

        return 1.0 if re.search(pattern, text) else 0.0
    if match_type == "contains":
        return 1.0 if pattern in text else 0.0
    return 0.5


def normalize_dataframe(df: pd.DataFrame, field_mapping: dict[str, str], rulebook: dict[str, Any]):
    fields = rulebook.get("fields", [])
    output_rows = []
    queue: list[QueueItem] = []
    audit_logs: list[dict[str, Any]] = []

    for idx, row in df.iterrows():
        out = {}
        scores = []

        for field_cfg in fields:
            field_name = field_cfg["field"]
            src_col = field_mapping.get(field_name)
            raw_val = row.get(src_col, "") if src_col else ""
            raw_text = "" if pd.isna(raw_val) else str(raw_val)
            rules = field_cfg.get("rules", [])

            candidates = []
            for rule in rules:
                match_score = _match_score(raw_text, rule.get("match", {}))
                if match_score == 0:
                    audit_logs.append(
                        {
                            "row_idx": int(idx),
                            "field": field_name,
                            "rule_id": rule.get("rule_id"),
                            "raw": raw_text,
                            "cleaned": "",
                            "out": "NO_MATCH",
                            "score": 0.0,
                        }
                    )
                    continue

                transform_cfg = rule.get("transform", {})
                cleaned = apply_transform(transform_cfg.get("type", field_name), raw_text, transform_cfg)
                validate_cfg = rule.get("validate", {})
                is_valid, fail_reason = apply_validator(validate_cfg.get("type", ""), cleaned, validate_cfg)
                score = compute_rule_score(match_score, cleaned != "", is_valid)
                out_status = "OK" if is_valid else "VALIDATION_FAIL"
                if fail_reason and "outlier" in fail_reason:
                    out_status = "OUTLIER"

                candidates.append((cleaned, score, rule.get("rule_id"), fail_reason))
                audit_logs.append(
                    {
                        "row_idx": int(idx),
                        "field": field_name,
                        "rule_id": rule.get("rule_id"),
                        "raw": raw_text,
                        "cleaned": cleaned,
                        "out": out_status,
                        "score": score,
                    }
                )

            valid_candidates = [c for c in candidates if c[3] is None]
            valid_candidates.sort(key=lambda x: x[1], reverse=True)

            if not candidates:
                queue.append(QueueItem(int(idx), field_name, "NO_MATCH", raw_text, "", [], "no_rule_matched", None))
                out[field_name] = ""
                continue

            if candidates and not valid_candidates:
                best = sorted(candidates, key=lambda x: x[1], reverse=True)[0]
                reason = "OUTLIER" if best[3] and "outlier" in best[3] else "VALIDATION_FAIL"
                queue.append(QueueItem(int(idx), field_name, reason, raw_text, best[0], [c[0] for c in candidates], best[3], None))
                out[field_name] = ""
                continue

            if len(valid_candidates) > 1 and abs(valid_candidates[0][1] - valid_candidates[1][1]) <= 0.05:
                top = valid_candidates[0]
                queue.append(
                    QueueItem(
                        int(idx),
                        field_name,
                        "AMBIGUOUS",
                        raw_text,
                        top[0],
                        [c[0] for c in valid_candidates[:3]],
                        "close_scores",
                        top[0],
                    )
                )
                out[field_name] = top[0]
                scores.append(top[1])
                continue

            chosen = valid_candidates[0]
            out[field_name] = chosen[0]
            scores.append(chosen[1])

        out["normalized_confidence"] = normalized_confidence(scores)
        output_rows.append(out)

    return pd.DataFrame(output_rows), queue, audit_logs


def suggest_rule_snippet(queue_item: dict[str, Any]) -> str:
    field = queue_item.get("field_name", "unknown_field")
    raw = queue_item.get("raw_value", "")
    chosen = queue_item.get("chosen_value") or queue_item.get("recommended_value") or ""
    return (
        f"- field: {field}\n"
        f"  confidence: 0.5\n"
        f"  proposed_rule:\n"
        f"    rule_id: {field}_suggested_001\n"
        f"    match:\n"
        f"      type: contains\n"
        f"      pattern: \"{raw}\"\n"
        f"    transform:\n"
        f"      type: {field}\n"
        f"    validate:\n"
        f"      type: regex\n"
        f"      pattern: \".*\"\n"
        f"  examples:\n"
        f"    - raw: \"{raw}\"\n"
        f"      cleaned: \"{chosen}\"\n"
        f"  exceptions:\n"
        f"    - \"빈값 또는 특수케이스는 기존 룰 유지\"\n"
    )
