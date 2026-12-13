"""The shapes the model must answer in."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.domain.models import Category
from app.domain.policy import ProbeDimension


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
