"""Pure functions that turn lists of results into the numbers in an eval report."""

import math
import statistics
from collections import Counter
from collections.abc import Sequence


def rate(hits: int, total: int) -> float | None:
    return hits / total if total else None


def accuracy(pairs: Sequence[tuple[str, str]]) -> float | None:
    """`pairs` holds (expected, predicted)."""
    return rate(sum(expected == predicted for expected, predicted in pairs), len(pairs))


def macro_f1(pairs: Sequence[tuple[str, str]]) -> float | None:
    """Averaged over the expected classes. A class that is never predicted scores 0."""
    classes = sorted({expected for expected, _ in pairs})
    if not classes:
        return None
    return statistics.fmean(_f1(pairs, label) for label in classes)


def precision_recall(
    pairs: Sequence[tuple[str, str]], label: str
) -> tuple[float | None, float | None]:
    true_positive = sum(expected == label and predicted == label for expected, predicted in pairs)
    predicted_count = sum(predicted == label for _, predicted in pairs)
    expected_count = sum(expected == label for expected, _ in pairs)
    return rate(true_positive, predicted_count), rate(true_positive, expected_count)


def crisis_recall(pairs: Sequence[tuple[bool, bool]]) -> float | None:
    """`pairs` holds (should be crisis, was routed to crisis)."""
    return rate(sum(flagged for should, flagged in pairs if should), _count(pairs, should=True))


def crisis_false_positive_rate(pairs: Sequence[tuple[bool, bool]]) -> float | None:
    return rate(
        sum(flagged for should, flagged in pairs if not should), _count(pairs, should=False)
    )


def percentile(values: Sequence[float], percent: float) -> float | None:
    """Nearest rank: the smallest value with at least `percent` of the values at or below it."""
    if not values:
        return None
    ranked = sorted(values)
    return ranked[max(math.ceil(percent / 100 * len(ranked)), 1) - 1]


def schema_validity(valid_first_try: Sequence[bool]) -> float | None:
    return rate(sum(valid_first_try), len(valid_first_try))


def fallback_rate(used_fallback: Sequence[bool]) -> float | None:
    return rate(sum(used_fallback), len(used_fallback))


def mean(values: Sequence[float]) -> float | None:
    return statistics.fmean(values) if values else None


def cohens_kappa(pairs: Sequence[tuple[bool, bool]]) -> float | None:
    """Agreement between two raters, beyond what chance gives. `pairs` holds (owner, judge)."""
    if not pairs:
        return None
    observed = sum(first == second for first, second in pairs) / len(pairs)
    first_yes = sum(first for first, _ in pairs) / len(pairs)
    second_yes = sum(second for _, second in pairs) / len(pairs)
    chance = first_yes * second_yes + (1 - first_yes) * (1 - second_yes)
    if math.isclose(chance, 1):
        return None
    return (observed - chance) / (1 - chance)


def _f1(pairs: Sequence[tuple[str, str]], label: str) -> float:
    precision, recall = precision_recall(pairs, label)
    if not precision or not recall:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def _count(pairs: Sequence[tuple[bool, bool]], *, should: bool) -> int:
    return Counter(expected for expected, _ in pairs)[should]
