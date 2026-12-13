import math

from hypothesis import given
from hypothesis import strategies as st

from app.domain.belief import probabilities, update
from app.domain.constants import AMBIGUOUS_FACTOR, EVIDENCE_WEIGHT, LOGODDS_CLIP
from app.domain.models import Category
from app.llm.schemas import CategoryEvidence, TurnEvidence

categories = st.sampled_from(list(Category))
items = st.builds(
    CategoryEvidence, category=categories, support=st.floats(-1, 1), quote=st.just("x")
)
turns = st.builds(
    TurnEvidence,
    evidence=st.lists(items, max_size=20),
    off_topic=st.booleans(),
    ambiguous=st.booleans(),
)
beliefs = st.dictionaries(
    st.sampled_from([category.value for category in Category]),
    st.floats(-LOGODDS_CLIP, LOGODDS_CLIP),
)


def _turn(*pairs, off_topic=False, ambiguous=False):
    evidence = [CategoryEvidence(category=c, support=s, quote="x") for c, s in pairs]
    return TurnEvidence(evidence=evidence, off_topic=off_topic, ambiguous=ambiguous)


@given(beliefs, turns)
def test_probabilities_are_finite_and_sum_to_one(logodds, turn):
    result = probabilities(update(logodds, turn))

    assert set(result) == {category.value for category in Category}
    assert all(math.isfinite(p) and 0 < p < 1 for p in result.values())
    assert math.isclose(sum(result.values()), 1)


@given(beliefs, st.booleans())
def test_no_evidence_changes_nothing(logodds, ambiguous):
    result = update(logodds, _turn(ambiguous=ambiguous))

    assert all(result[c.value] == logodds.get(c.value, 0.0) for c in Category)


@given(beliefs, categories, st.floats(0, 1))
def test_positive_support_never_lowers_a_category(logodds, category, support):
    after = update(logodds, _turn((category, support)))

    before = probabilities(logodds)[category.value]
    assert probabilities(after)[category.value] >= before - 1e-12


@given(st.lists(turns, max_size=12))
def test_logodds_stay_clipped(history):
    logodds: dict[str, float] = {}
    for turn in history:
        logodds = update(logodds, turn)

    assert all(-LOGODDS_CLIP <= value <= LOGODDS_CLIP for value in logodds.values())


@given(st.lists(items, max_size=8), st.randoms())
def test_order_within_a_turn_does_not_matter(evidence, random):
    shuffled = random.sample(evidence, len(evidence))
    one = TurnEvidence(evidence=evidence, off_topic=False, ambiguous=False)
    other = one.model_copy(update={"evidence": shuffled})

    assert update({}, one) == update({}, other)


def test_off_topic_turn_is_ignored():
    result = update({}, _turn((Category.TRAUMA, 1.0), off_topic=True))

    assert result["trauma"] == 0


def test_ambiguous_turn_counts_for_less():
    result = update({}, _turn((Category.TRAUMA, 1.0), ambiguous=True))

    assert result["trauma"] == EVIDENCE_WEIGHT * AMBIGUOUS_FACTOR


def test_repeating_a_category_does_not_stack():
    result = update({}, _turn((Category.TRAUMA, 1.0), (Category.TRAUMA, 1.0)))

    assert result["trauma"] == EVIDENCE_WEIGHT
