import pytest

from app.domain.constants import MAX_TURNS, OFF_TOPIC_LIMIT
from app.domain.models import Category, SessionState
from app.domain.policy import (
    DIMENSIONS,
    Continue,
    OfferTop2,
    OutOfScope,
    ProbeDimension,
    Screen,
    decide,
    top_two,
)

COVERED = {"depression", "anxiety", "trauma", "alcohol"}


def _probabilities(**leaders):
    """The named categories get the given values and the others share what is left."""
    rest = (1 - sum(leaders.values())) / (len(Category) - len(leaders))
    return {category.value: leaders.get(category.value, rest) for category in Category}


def _decide(probabilities, turn=1, off_topic=0, state=SessionState.REFINE):
    return decide(state, probabilities, turn, off_topic, COVERED)


def test_confident_covered_category_is_screened():
    assert _decide(_probabilities(trauma=0.85)) == Screen(Category.TRAUMA)


@pytest.mark.parametrize("category", ["bipolar", "drug_use"])
def test_confident_category_without_a_questionnaire_is_out_of_scope(category):
    assert _decide(_probabilities(**{category: 0.85})) == OutOfScope("category not covered")


def test_enough_off_topic_turns_end_the_session():
    result = _decide(_probabilities(trauma=0.85), off_topic=OFF_TOPIC_LIMIT)

    assert result == OutOfScope("off topic")


def test_unsure_turn_probes_the_two_leading_categories():
    result = _decide(_probabilities(anxiety=0.4, depression=0.3), turn=2)

    assert isinstance(result, Continue)
    assert result.probe_target.pair == (Category.ANXIETY, Category.DEPRESSION)
    assert result.probe_target.dimension is ProbeDimension.PHYSICAL


def test_pair_without_its_own_dimensions_uses_the_default():
    result = _decide(_probabilities(bipolar=0.4, ocd=0.3))

    assert result.probe_target.dimension is DIMENSIONS.default[0]


def test_close_covered_categories_are_offered_at_the_limit():
    result = _decide(_probabilities(anxiety=0.45, depression=0.4), turn=MAX_TURNS)

    assert result == OfferTop2((Category.ANXIETY, Category.DEPRESSION))


def test_tie_at_the_limit_is_offered_in_category_order():
    result = _decide(_probabilities(anxiety=0.4, depression=0.4), turn=MAX_TURNS)

    assert result == OfferTop2((Category.DEPRESSION, Category.ANXIETY))


def test_tie_prefers_the_category_with_a_questionnaire():
    pair = top_two(_probabilities(trauma=0.5, bipolar=0.2, anxiety=0.2), COVERED)

    assert pair == (Category.TRAUMA, Category.ANXIETY)


@pytest.mark.parametrize(
    "leaders", [{"bipolar": 0.4, "anxiety": 0.3}, {"anxiety": 0.4, "ocd": 0.3}]
)
def test_uncovered_category_in_the_top_two_at_the_limit_is_out_of_scope(leaders):
    result = _decide(_probabilities(**leaders), turn=MAX_TURNS)

    assert result == OutOfScope("turn limit without a clear category")


def test_no_evidence_at_the_limit_is_out_of_scope():
    assert _decide(_probabilities(), turn=MAX_TURNS) == OutOfScope("no evidence")


def test_states_outside_the_conversation_are_rejected():
    with pytest.raises(ValueError):
        _decide(_probabilities(), state=SessionState.INSTRUMENT)
