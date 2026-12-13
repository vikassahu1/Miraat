import re
from collections import deque
from decimal import Decimal

from pydantic import BaseModel

from app.llm.client import CallStats, LLMError, LLMResult

KEYWORDS: dict[str, tuple[str, ...]] = {
    "depression": ("sad", "depressed", "hopeless", "empty", "worthless", "no interest"),
    "anxiety": ("anxious", "worry", "worried", "panic", "nervous", "on edge"),
    "trauma": ("trauma", "flashback", "nightmare", "assault", "abuse"),
    "alcohol": ("alcohol", "drink", "drinking", "drunk", "hangover"),
    "drug_use": ("drug", "drugs", "cocaine", "cannabis", "opioid"),
}

PLACEHOLDER_QUESTIONS = (
    "Can you tell me more about how this has been affecting you?",
    "How long have you been feeling this way?",
    "Has it changed how you sleep, eat or spend time with other people?",
    "What does a difficult day look like for you right now?",
)


class FakeEvidenceExtractor:
    """Stands in for the LLM extractor until phase 2, so the flow can be built without one."""

    def extract(self, text: str) -> dict[str, int]:
        """Counts, per category, how many of its keywords appear in the text."""
        lowered = text.lower()
        hits = {
            category: sum(1 for word in words if re.search(rf"\b{re.escape(word)}", lowered))
            for category, words in KEYWORDS.items()
        }
        return {category: count for category, count in hits.items() if count}


class FakeLLMClient:
    """Answers each call with the next queued object, or raises the next queued error."""

    def __init__(self, *outcomes: BaseModel | LLMError) -> None:
        self._outcomes = deque(outcomes)
        self.prompt_ids: list[str] = []

    async def generate_structured[T: BaseModel](
        self,
        *,
        schema: type[T],
        system: str,
        user: str,
        model: str,
        prompt_id: str,
        prompt_version: str,
        timeout_s: float,
    ) -> LLMResult[T]:
        self.prompt_ids.append(prompt_id)
        outcome = self._outcomes.popleft()
        if isinstance(outcome, LLMError):
            raise outcome
        if not isinstance(outcome, schema):
            raise TypeError(f"queued {type(outcome).__name__}, asked for {schema.__name__}")
        stats = CallStats(latency_ms=0, tokens_in=0, tokens_out=0, cost_usd=Decimal(0))
        return LLMResult(parsed=outcome, raw_text=outcome.model_dump_json(), stats=stats)
