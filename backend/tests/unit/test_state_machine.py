from itertools import product

import pytest

from app.domain.models import SessionState
from app.domain.state_machine import TRANSITIONS, InvalidTransition, transition

S = SessionState

ALLOWED = [
    (S.CONSENT, S.INTAKE),
    (S.CONSENT, S.ABANDONED),
    (S.INTAKE, S.REFINE),
    (S.INTAKE, S.CRISIS),
    (S.INTAKE, S.OUT_OF_SCOPE),
    (S.INTAKE, S.ABANDONED),
    (S.REFINE, S.REFINE),
    (S.REFINE, S.INSTRUMENT),
    (S.REFINE, S.CRISIS),
    (S.REFINE, S.OUT_OF_SCOPE),
    (S.REFINE, S.ABANDONED),
    (S.INSTRUMENT, S.REPORT),
    (S.INSTRUMENT, S.CRISIS),
    (S.INSTRUMENT, S.ABANDONED),
]
FORBIDDEN = [pair for pair in product(S, S) if pair not in ALLOWED]


@pytest.mark.parametrize(("source", "target"), ALLOWED)
def test_allowed_transition_keeps_its_reason(source, target):
    change = transition(source, target, "because")

    assert (change.source, change.target, change.reason) == (source, target, "because")


@pytest.mark.parametrize(("source", "target"), FORBIDDEN)
def test_every_other_pair_is_refused(source, target):
    with pytest.raises(InvalidTransition):
        transition(source, target, "because")


def test_table_covers_the_eight_states():
    assert set(TRANSITIONS) == set(S)
    assert len(S) == 8
