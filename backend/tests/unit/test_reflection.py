import asyncio

import pytest
from pydantic import ValidationError

from app.llm.client import LLMTimeout
from app.llm.fake import FakeLLMClient
from app.llm.schemas import Reflection
from app.reports.reflection import write_reflection

MESSAGES = ["I can't sleep before work.", "I keep worrying about money."]
TEXT = "You described trouble sleeping and worry about money."


def _write(outcome):
    return asyncio.run(write_reflection(MESSAGES, FakeLLMClient(outcome)))


def test_grounded_reflection_is_used():
    result = _write(Reflection(text=f"{TEXT}\n## Extra", quotes=["can't sleep", "money"]))

    assert result.text == f"{TEXT} ## Extra"


@pytest.mark.parametrize("quotes", [[], [""], ["I feel hopeless"], ["money", "made up"]])
def test_ungrounded_quote_leaves_the_section_out(quotes):
    assert _write(Reflection(text=TEXT, quotes=quotes)).text is None


@pytest.mark.parametrize(
    "text", ["You have an anxiety disorder.", "Sertraline may help.", "See example.com."]
)
def test_blocked_wording_leaves_the_section_out(text):
    assert _write(Reflection(text=text, quotes=["money"])).text is None


def test_no_answer_leaves_the_section_out():
    assert _write(LLMTimeout("slow")).text is None


def test_long_text_is_not_valid_output():
    with pytest.raises(ValidationError):
        Reflection(text="word " * 81, quotes=["money"])
