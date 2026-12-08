from dataclasses import dataclass

from app.instruments.registry import Band, Instrument


class InvalidAnswers(ValueError):
    pass


@dataclass(frozen=True)
class ScoreResult:
    total: int
    band: Band
    safety_flags: list[str]


def score(instrument: Instrument, answers: dict[str, int]) -> ScoreResult:
    """Scores answers keyed by item id, each holding the score of the chosen option."""
    item_ids = {item.id for item in instrument.items}
    if missing := item_ids - answers.keys():
        raise InvalidAnswers(f"unanswered items: {sorted(missing)}")
    if unknown := answers.keys() - item_ids:
        raise InvalidAnswers(f"unknown items: {sorted(unknown)}")
    if invalid := [item.id for item in instrument.items if answers[item.id] not in item.scores]:
        raise InvalidAnswers(f"score not allowed for items: {invalid}")

    total = sum(answers.values())
    return ScoreResult(
        total=total,
        band=next(band for band in instrument.bands if band.min <= total <= band.max),
        safety_flags=[
            rule.flag
            for rule in instrument.safety_items
            if answers[rule.item_id] > rule.greater_than
        ],
    )
