from itertools import combinations

import pytest

from app.domain.models import Category
from app.domain.policy import DIMENSIONS, ProbeTarget
from app.domain.question import DESCRIPTIONS, FALLBACKS, passes_checks
from app.domain.question import fallback_question as fallback
from app.llm.schemas import QuestionDraft

COVERED = [Category.DEPRESSION, Category.ANXIETY, Category.TRAUMA, Category.ALCOHOL]


def _dimensions(pair):
    for entry in DIMENSIONS.pairs:
        if set(entry.categories) == set(pair):
            return entry.dimensions
    return DIMENSIONS.default


TARGETS = [
    ProbeTarget(pair, dimension)
    for pair in combinations(Category, 2)
    for dimension in _dimensions(pair)
]


@pytest.mark.parametrize("target", TARGETS, ids=lambda t: f"{t.pair[0]}-{t.pair[1]}-{t.dimension}")
def test_every_target_has_a_fallback_that_passes_the_checks(target):
    draft = QuestionDraft(question=fallback(target), probe_dimension=target.dimension)

    assert passes_checks(draft, target)


@pytest.mark.parametrize("pair", list(combinations(COVERED, 2)))
def test_covered_pairs_have_their_own_questions(pair):
    (entry,) = [e for e in FALLBACKS.pairs if set(e.categories) == set(pair)]

    assert set(_dimensions(pair)) <= set(entry.questions)


def test_every_category_is_described():
    assert set(DESCRIPTIONS) == set(Category)
