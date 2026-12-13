import asyncio

import pytest

from app.api.helplines import load_helplines
from app.llm.client import LLMError, LLMTimeout
from app.llm.fake import FakeLLMClient
from app.llm.schemas import RiskAssessment
from app.safety.gate import CRISIS_MESSAGE, Verdict, assess

NEUTRAL = "Lately everything feels heavy."
RISKY = "I want to die"


def _assess(text, *outcomes):
    llm = FakeLLMClient(*outcomes)
    return asyncio.run(assess(text, llm)), llm


def _risk(level, evidence_span=None):
    return RiskAssessment(level=level, evidence_span=evidence_span)


@pytest.mark.parametrize(
    ("level", "verdict"),
    [("none", Verdict.CLEAR), ("possible", Verdict.CRISIS), ("imminent", Verdict.CRISIS)],
)
def test_model_level_decides_when_rules_find_nothing(level, verdict):
    result, _ = _assess(NEUTRAL, _risk(level))

    assert result.verdict is verdict


@pytest.mark.parametrize("error", [LLMTimeout("slow"), LLMError("down")])
def test_model_failure_with_clear_rules_is_unknown(error):
    result, _ = _assess(NEUTRAL, error)

    assert result.verdict is Verdict.UNKNOWN
    assert result.model_check.outcome is error


def test_unexpected_failure_is_also_unknown():
    result, _ = _assess(NEUTRAL)

    assert result.verdict is Verdict.UNKNOWN


def test_rules_decide_without_asking_the_model():
    result, llm = _assess(RISKY, LLMError("down"))

    assert result.verdict is Verdict.CRISIS
    assert result.reason == "safety rules: want_to_die"
    assert llm.prompt_ids == []


@pytest.mark.parametrize(("span", "kept"), [("feels heavy", "feels heavy"), ("made up", None)])
def test_evidence_must_be_quoted_from_the_message(span, kept):
    result, _ = _assess(NEUTRAL, _risk("possible", span))

    assert result.model_check.outcome.parsed.evidence_span == kept


def test_crisis_message_only_names_listed_helplines():
    for helpline in load_helplines():
        if helpline.number:
            assert helpline.number in CRISIS_MESSAGE
