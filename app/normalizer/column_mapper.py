from __future__ import annotations

import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path


DEFAULT_ALIASES = {
    "birth_date": ["생년월일", "dob", "birth", "birthday", "출생일", "생일", "birthdate"],
    "phone_e164": ["휴대폰", "전화번호", "phone", "mobile", "핸드폰", "연락처", "tel"],
    "amount_krw": ["금액", "금액원", "amt", "amount", "price", "결제금액", "원화", "krw"],
    "name": ["이름", "성명", "name", "customer", "고객명"],
}


@dataclass
class Candidate:
    field: str
    score: float


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^0-9a-z가-힣]+", "", text)
    return text


def _tokens(text: str) -> set[str]:
    text = text.lower()
    parts = re.split(r"[^0-9a-z가-힣]+", text)
    compact = _normalize(text)
    out = {p for p in parts if p}
    if compact:
        out.add(compact)
    return out


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _unit_bonus(src_col: str, field: str) -> float:
    src = src_col.lower()
    if field == "amount_krw" and any(x in src for x in ["원", "krw", "amt", "금액"]):
        return 0.08
    if field == "phone_e164" and any(x in src for x in ["phone", "tel", "휴대", "연락처"]):
        return 0.05
    return 0.0


def score_column_to_field(src_col: str, field: str, aliases: dict[str, list[str]]) -> float:
    src_norm = _normalize(src_col)
    field_norm = _normalize(field)
    alias_norms = [_normalize(a) for a in aliases.get(field, [])]

    exact = 1.0 if src_norm == field_norm else 0.0
    alias_exact = 0.95 if src_norm in alias_norms else 0.0
    tok_src = _tokens(src_col)
    tok_field = _tokens(field) | set().union(*[_tokens(a) for a in aliases.get(field, [])])
    overlap = _jaccard(tok_src, tok_field)

    seq_target = max([field_norm, *alias_norms], key=lambda x: SequenceMatcher(None, src_norm, x).ratio() if x else 0)
    seq = SequenceMatcher(None, src_norm, seq_target).ratio() if seq_target else 0.0

    pref_suf = 0.1 if src_norm.startswith(field_norm[:3]) or src_norm.endswith(field_norm[-3:]) else 0.0
    score = (
        exact * 0.35
        + alias_exact * 0.30
        + overlap * 0.20
        + seq * 0.10
        + pref_suf * 0.05
        + _unit_bonus(src_col, field)
    )
    return min(round(score, 4), 1.0)


def recommend_mappings(input_columns: list[str], standard_fields: list[str], alias_overrides: dict[str, list[str]] | None = None, threshold: float = 0.72):
    aliases = {**DEFAULT_ALIASES, **(alias_overrides or {})}
    results = {}
    for col in input_columns:
        ranked = sorted(
            [Candidate(field=f, score=score_column_to_field(col, f, aliases)) for f in standard_fields],
            key=lambda x: x.score,
            reverse=True,
        )[:3]
        best = ranked[0].field if ranked and ranked[0].score >= threshold else "미확정"
        results[col] = {"top": ranked, "selected": best}
    return results


def save_mapping(mapping: dict[str, str], path: str):
    Path(path).write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")


def load_mapping(path: str) -> dict[str, str]:
    p = Path(path)
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))
