"""The one part of a report a model words: a short restatement of what the user shared."""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.constants import REFLECTION_TIMEOUT_S
from app.domain.question import has_blocked_words
from app.llm.call import ModelCall, call_model
from app.llm.client import LLMClient, LLMResult
from app.llm.prompts import load_prompt
from app.llm.schemas import Reflection


@dataclass(frozen=True)
class WrittenReflection:
    call: ModelCall[Reflection]
    # None when the section has to be left out.
    text: str | None = None


async def write_reflection(messages: Sequence[str], llm: LLMClient) -> WrittenReflection:
    """`messages` holds the user's own redacted turns, oldest first."""
    prompt = load_prompt("reflection")
    call = await call_model(
        llm,
        prompt,
        Reflection,
        system=prompt.text,
        user=json.dumps({"messages": list(messages)}, ensure_ascii=False),
        timeout_s=REFLECTION_TIMEOUT_S,
    )
    if isinstance(call.outcome, LLMResult) and is_grounded(call.outcome.parsed, messages):
        # One line, so the text cannot start a section of its own.
        return WrittenReflection(call, " ".join(call.outcome.parsed.text.split()))
    return WrittenReflection(call)


def is_grounded(reflection: Reflection, messages: Sequence[str]) -> bool:
    quotes_are_real = bool(reflection.quotes) and all(
        quote and any(quote in message for message in messages) for quote in reflection.quotes
    )
    return quotes_are_real and not has_blocked_words(reflection.text)
