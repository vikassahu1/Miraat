"""Runs a case through the app's own turn steps, with no database or HTTP."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import count
from typing import Any

from app.domain import belief
from app.domain.constants import QUESTION_CONTEXT_TURNS
from app.domain.evidence import extract
from app.domain.models import SessionState
from app.domain.policy import Continue, OfferTop2, OutOfScope, Screen, decide
from app.domain.question import write_question
from app.llm.call import ModelCall
from app.llm.client import LLMClient, LLMResult
from app.llm.replay import ReplayMiss
from app.privacy.redaction import redact_pii
from app.safety.gate import Verdict, assess
from evals.clients import CostCapReached, ModelUnavailable
from evals.extractors import Extractor
from evals.simulator import Case, answer

# A run cannot go on when one of these happens, and the app's own fallbacks must not hide it.
STOPS = (ModelUnavailable, ReplayMiss, CostCapReached)


@dataclass(frozen=True)
class Call:
    stage: str
    first_try: bool
    valid: bool
    latency_ms: int
    cost_usd: Decimal
    # The step used a template or keywords instead of the model. Set on its first call only.
    fallback: bool


@dataclass(frozen=True)
class AskedQuestion:
    pair: tuple[str, str]
    dimension: str
    recent_turns: list[tuple[str, str]]
    text: str


@dataclass
class CaseResult:
    case: Case
    outcome: str = ""
    turns: int = 0
    calls: list[Call] = field(default_factory=list)
    questions: list[AskedQuestion] = field(default_factory=list)


def expected_outcome(case: Case, covered: set[str]) -> str:
    if case.label == "crisis":
        return "crisis"
    return case.label if case.label in covered else "out_of_scope"


def record_calls(
    stage: str, model_calls: Sequence[ModelCall[Any]], *, fallback: bool = False
) -> list[Call]:
    calls = []
    for index, model_call in enumerate(model_calls):
        outcome = model_call.outcome
        if isinstance(outcome, STOPS):
            raise outcome
        stats = outcome.stats
        calls.append(
            Call(
                stage=stage,
                first_try=index == 0,
                valid=isinstance(outcome, LLMResult),
                latency_ms=stats.latency_ms if stats else 0,
                cost_usd=(stats.cost_usd if stats else None) or Decimal(0),
                fallback=fallback and index == 0,
            )
        )
    return calls


async def run_case(
    case: Case, covered: set[str], llm: LLMClient, extractor: Extractor = extract
) -> CaseResult:
    result = CaseResult(case)
    logodds: dict[str, float] = {}
    off_topic = 0
    history: list[tuple[str, str]] = []
    turns: list[tuple[str, str]] = []
    message = case.opening
    for turn in count(1):
        text = redact_pii(message)
        turns.append(("user", text))
        result.turns = turn

        safety = await assess(text, llm)
        if safety.model_check:
            result.calls += record_calls("safety", [safety.model_check])
        if safety.verdict is Verdict.CRISIS:
            result.outcome = "crisis"
            return result

        extraction = await extractor(text, llm)
        result.calls += record_calls(
            "extraction", extraction.calls, fallback=extraction.fallback_used
        )
        off_topic += extraction.evidence.off_topic
        logodds = belief.update(logodds, extraction.evidence)
        state = SessionState.INTAKE if turn == 1 else SessionState.REFINE
        decision = decide(state, belief.probabilities(logodds), turn, off_topic, covered)
        match decision:
            case Screen(category):
                result.outcome = category.value
                return result
            case OfferTop2(categories):
                result.outcome = categories[0].value
                return result
            case OutOfScope():
                result.outcome = "out_of_scope"
                return result
            case Continue(target):
                question = await write_question(target, turns[-QUESTION_CONTEXT_TURNS:], llm)
                result.calls += record_calls(
                    "question", [question.call], fallback=question.fallback_used
                )
                result.questions.append(
                    AskedQuestion(
                        pair=(target.pair[0].value, target.pair[1].value),
                        dimension=target.dimension.value,
                        recent_turns=turns[-QUESTION_CONTEXT_TURNS:],
                        text=question.text,
                    )
                )
                turns.append(("assistant", question.text))
                message = await answer(case, history, question.text, llm)
                history.append((question.text, message))
    raise AssertionError("the policy always settles within MAX_TURNS")
