from dataclasses import dataclass

from app.domain.models import SessionState

S = SessionState

TRANSITIONS: dict[SessionState, frozenset[SessionState]] = {
    S.CONSENT: frozenset({S.INTAKE, S.ABANDONED}),
    S.INTAKE: frozenset({S.REFINE, S.CRISIS, S.OUT_OF_SCOPE, S.ABANDONED}),
    S.REFINE: frozenset({S.REFINE, S.INSTRUMENT, S.CRISIS, S.OUT_OF_SCOPE, S.ABANDONED}),
    S.INSTRUMENT: frozenset({S.REPORT, S.CRISIS, S.ABANDONED}),
    S.REPORT: frozenset(),
    S.CRISIS: frozenset(),
    S.OUT_OF_SCOPE: frozenset(),
    S.ABANDONED: frozenset(),
}


class InvalidTransition(Exception):
    pass


@dataclass(frozen=True)
class Transition:
    source: SessionState
    target: SessionState
    reason: str


def transition(current: SessionState, to_state: SessionState, reason: str) -> Transition:
    """Checks the move against the table. The caller stores the new state and the reason."""
    if to_state not in TRANSITIONS[current]:
        raise InvalidTransition(f"{current.value} -> {to_state.value}")
    return Transition(current, to_state, reason)
