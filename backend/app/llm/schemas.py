"""The shapes the model must answer in."""

from typing import Literal

from pydantic import BaseModel, Field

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
