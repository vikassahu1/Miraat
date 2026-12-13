"""The shapes the model must answer in."""

from typing import Literal

from pydantic import BaseModel, Field

from app.domain.models import Category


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
