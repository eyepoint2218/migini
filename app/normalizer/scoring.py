from __future__ import annotations


def compute_rule_score(match_score: float, transform_success: bool, validation_success: bool) -> float:
    score = match_score * 0.5
    score += 0.25 if transform_success else 0
    score += 0.25 if validation_success else 0
    return round(score, 4)


def normalized_confidence(field_scores: list[float]) -> float:
    if not field_scores:
        return 0.0
    return round(sum(field_scores) / len(field_scores), 4)
