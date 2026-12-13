"""The shapes the model must answer in."""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.domain.models import Category
from app.domain.policy import ProbeDimension

# Schema fields that carry free text. Add any new one here.
TEXT_FIELDS = frozenset({"quote", "quotes", "evidence_span", "question", "text"})


def without_text(value: Any) -> Any:
    """A model answer with the fields that can repeat user text removed."""
    if isinstance(value, dict):
        return {key: without_text(item) for key, item in value.items() if key not in TEXT_FIELDS}
    if isinstance(value, list):
        return [without_text(item) for item in value]
    return value


class RiskAssessment(BaseModel):
    level: Literal["none", "possible", "imminent"]
    evidence_span: str | None


class CategoryEvidence(BaseModel):
    category: Category
    support: float = Field(ge=-1, le=1)
    quote: str | None


class TurnEvidence(BaseModel):
    evidence: list[CategoryEvidence]
    off_topic: bool
    ambiguous: bool


class QuestionDraft(BaseModel):
    question: str = Field(max_length=280)
    probe_dimension: ProbeDimension


class Reflection(BaseModel):
    text: str
    quotes: list[str]

    @field_validator("text")
    @classmethod
    def _is_short(cls, text: str) -> str:
        if len(text.split()) > 80:
            raise ValueError("text is longer than 80 words")
        return text
