import asyncio
import json

import pytest

from app.domain.models import Category
from app.domain.policy import ProbeDimension, ProbeTarget
from app.domain.question import fallback_question, write_question
from app.llm.client import CallStats, LLMOutputInvalid, LLMTimeout
from app.llm.fake import FakeLLMClient
from app.llm.schemas import QuestionDraft

TARGET = ProbeTarget((Category.DEPRESSION, Category.ANXIETY), ProbeDimension.PHYSICAL)
TURNS = [("user", "I have been feeling off.")]
GOOD = "Have you noticed any change in how well you sleep?"


def _write(outcome):
    return asyncio.run(write_question(TARGET, TURNS, FakeLLMClient(outcome)))


def _draft(question, dimension=ProbeDimension.PHYSICAL):
    return QuestionDraft(question=question, probe_dimension=dimension)


def test_good_question_is_used():
    result = _write(_draft(f"  {GOOD}  "))

    assert (result.text, result.fallback_used) == (GOOD, False)


@pytest.mark.parametrize(
    "question",
    [
        "Tell me about your sleep.",
        "Do you sleep? Do you eat?",
        "Were you ever diagnosed with anything?",
        "Could this be a sleep disorder?",
        "Do you think you have trouble sleeping?",
        "Has anyone mentioned PTSD to you?",
        "Are you taking Sertraline for it?",
        "How has [PERSON] reacted?",
        "Did you write to [EMAIL]?",
        "Did you call [PHONE]?",
        "Have you read https://example.org?",
        "Have you tried sleepfix.com?",
    ],
)
def test_failing_question_is_replaced(question):
    result = _write(_draft(question))

    assert (result.text, result.fallback_used) == (fallback_question(TARGET), True)


def test_question_about_another_dimension_is_replaced():
    result = _write(_draft(GOOD, ProbeDimension.SOCIAL))

    assert result.fallback_used


@pytest.mark.parametrize(
    "error", [LLMTimeout("slow"), LLMOutputInvalid("too long", CallStats(latency_ms=1))]
)
def test_missing_answer_is_replaced(error):
    result = _write(error)

    assert (result.text, result.fallback_used) == (fallback_question(TARGET), True)


def test_overlong_question_is_not_valid_output():
    with pytest.raises(ValueError):
        _draft("a" * 280 + "?")


def test_model_is_given_the_target_and_turns_as_data():
    class Capture(FakeLLMClient):
        async def generate_structured(self, **request):
            self.request = json.loads(request["user"])
            return await super().generate_structured(**request)

    llm = Capture(_draft(GOOD))
    asyncio.run(write_question(TARGET, TURNS, llm))

    assert llm.request["probe_dimension"] == "physical"
    assert len(llm.request["possibilities"]) == 2
    assert llm.request["recent_turns"] == [{"role": "user", "text": TURNS[0][1]}]
