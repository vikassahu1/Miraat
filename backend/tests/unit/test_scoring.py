import pytest

from app.instruments.registry import load_instruments
from app.instruments.scoring import InvalidAnswers, score

INSTRUMENTS = load_instruments()

# Published ranges: (lowest, highest total) for each band, in order.
BANDS = {
    "phq9": [(0, 4), (5, 9), (10, 14), (15, 19), (20, 27)],
    "gad7": [(0, 4), (5, 9), (10, 14), (15, 21)],
    "pcl5": [(0, 32), (33, 80)],
    "audit": [(0, 7), (8, 15), (16, 19), (20, 40)],
}
LABELS = {
    "phq9": ["minimal", "mild", "moderate", "moderately severe", "severe"],
    "gad7": ["minimal", "mild", "moderate", "severe"],
    "pcl5": ["below the commonly used cut-off", "may warrant further assessment"],
    "audit": ["low risk", "increasing risk", "higher risk", "possible dependence"],
}
ITEM_COUNTS = {"phq9": 9, "gad7": 7, "pcl5": 20, "audit": 10}


def answers_totalling(instrument, total):
    """Raises items from zero, largest step first, until they add up to total."""
    answers = {item.id: 0 for item in instrument.items}
    remaining = total
    # AUDIT's last two items only move in twos, so they are filled first.
    for item in reversed(instrument.items):
        answers[item.id] = max(value for value in item.scores if value <= remaining)
        remaining -= answers[item.id]
    assert remaining == 0
    return answers


def boundary_totals():
    for instrument_id, ranges in BANDS.items():
        highest = ranges[-1][1]
        for (low, high), label in zip(ranges, LABELS[instrument_id], strict=True):
            for total in {low, low + 1, high - 1, high}:
                if 0 <= total <= highest:
                    yield instrument_id, total, label


def test_the_expected_instruments_are_loaded():
    assert set(INSTRUMENTS) == set(BANDS)
    assert {key: len(value.items) for key, value in INSTRUMENTS.items()} == ITEM_COUNTS


@pytest.mark.parametrize(("instrument_id", "total", "label"), sorted(boundary_totals()))
def test_band_boundaries(instrument_id, total, label):
    instrument = INSTRUMENTS[instrument_id]

    result = score(instrument, answers_totalling(instrument, total))

    assert (result.total, result.band.label) == (total, label)


@pytest.mark.parametrize("instrument_id", BANDS)
def test_all_lowest_and_all_highest(instrument_id):
    instrument = INSTRUMENTS[instrument_id]

    lowest = score(instrument, {item.id: min(item.scores) for item in instrument.items})
    highest = score(instrument, {item.id: max(item.scores) for item in instrument.items})

    assert (lowest.total, highest.total) == (0, BANDS[instrument_id][-1][1])


def test_audit_last_two_items_score_0_2_or_4():
    audit = INSTRUMENTS["audit"]

    assert [item.scores for item in audit.items[-2:]] == [{0, 2, 4}, {0, 2, 4}]
    assert all(item.scores == {0, 1, 2, 3, 4} for item in audit.items[:-2])
    with pytest.raises(InvalidAnswers):
        score(audit, answers_totalling(audit, 0) | {"9": 1})


@pytest.mark.parametrize(("item_9", "flags"), [(0, []), (1, ["self_harm_thoughts"])])
def test_phq9_item_9_raises_the_safety_flag(item_9, flags):
    phq9 = INSTRUMENTS["phq9"]

    result = score(phq9, answers_totalling(phq9, 0) | {"9": item_9})

    assert result.safety_flags == flags


@pytest.mark.parametrize(
    "change",
    [
        lambda answers: answers.pop("1"),
        lambda answers: answers.update({"99": 0}),
        lambda answers: answers.update({"1": 4}),
        lambda answers: answers.update({"1": -1}),
    ],
    ids=["missing item", "unknown item", "score too high", "negative score"],
)
def test_bad_answers_are_rejected(change):
    phq9 = INSTRUMENTS["phq9"]
    answers = answers_totalling(phq9, 0)
    change(answers)

    with pytest.raises(InvalidAnswers):
        score(phq9, answers)
