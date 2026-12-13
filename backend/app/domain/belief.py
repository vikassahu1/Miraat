"""Keeps a log-odds score per category and turns the scores into probabilities."""

import math

from app.domain.constants import AMBIGUOUS_FACTOR, EVIDENCE_WEIGHT, LOGODDS_CLIP
from app.domain.models import Category
from app.llm.schemas import TurnEvidence


def update(logodds: dict[str, float], evidence: TurnEvidence) -> dict[str, float]:
    updated = {category.value: logodds.get(category.value, 0.0) for category in Category}
    if evidence.off_topic:
        return updated

    weight = EVIDENCE_WEIGHT * (AMBIGUOUS_FACTOR if evidence.ambiguous else 1.0)
    for category, support in _support_by_category(evidence).items():
        updated[category] = _clip(updated[category] + weight * support, LOGODDS_CLIP)
    return updated


def probabilities(logodds: dict[str, float]) -> dict[str, float]:
    weights = {category.value: math.exp(logodds.get(category.value, 0.0)) for category in Category}
    total = sum(weights.values())
    return {category: weight / total for category, weight in weights.items()}


def _support_by_category(evidence: TurnEvidence) -> dict[str, float]:
    """A category listed twice in one turn still counts for at most one full piece of evidence."""
    support: dict[str, list[float]] = {}
    for item in evidence.evidence:
        support.setdefault(item.category.value, []).append(item.support)
    return {category: _clip(math.fsum(values), 1.0) for category, values in support.items()}


def _clip(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))
