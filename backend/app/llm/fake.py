import json
import re
from collections import deque
from decimal import Decimal

from pydantic import BaseModel

from app.llm.client import CallStats, LLMError, LLMResult
from app.llm.schemas import (
    CategoryEvidence,
    QuestionDraft,
    Reflection,
    RiskAssessment,
    TurnEvidence,
)

WRITTEN_QUESTION = "What has this been like for you?"
WRITTEN_REFLECTION = "You described how things have felt lately."

KEYWORDS: dict[str, tuple[str, ...]] = {
    "depression": ("sad", "depressed", "hopeless", "empty", "worthless", "no interest"),
    "anxiety": ("anxious", "worry", "worried", "panic", "nervous", "on edge"),
    "trauma": ("trauma", "flashback", "nightmare", "assault", "abuse"),
    "alcohol": ("alcohol", "drink", "drinking", "drunk", "hangover"),
    "drug_use": ("drug", "drugs", "cocaine", "cannabis", "opioid"),
}


class FakeEvidenceExtractor:
    """A keyword stand-in for the model's evidence, for runs without one."""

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


class KeywordLLM:
    """Finds no risk, and supports each category whose keywords appear in the message."""

    def __init__(self) -> None:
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
        answer: BaseModel
        if schema is RiskAssessment:
            answer = RiskAssessment(level="none", evidence_span=None)
        elif schema is Reflection:
            messages = json.loads(user)["messages"]
            answer = Reflection(text=WRITTEN_REFLECTION, quotes=messages[:1])
        elif schema is QuestionDraft:
            dimension = json.loads(user)["probe_dimension"]
            answer = QuestionDraft(question=WRITTEN_QUESTION, probe_dimension=dimension)
        else:
            answer = TurnEvidence(
                evidence=[
                    CategoryEvidence(category=category, support=1.0, quote=user)
                    for category in FakeEvidenceExtractor().extract(user)
                ],
                off_topic=False,
                ambiguous=False,
            )
        return await FakeLLMClient(answer).generate_structured(
            schema=schema,
            system=system,
            user=user,
            model=model,
            prompt_id=prompt_id,
            prompt_version=prompt_version,
            timeout_s=timeout_s,
        )
