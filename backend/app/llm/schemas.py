"""The shapes the model must answer in."""

from typing import Literal

from pydantic import BaseModel


class RiskAssessment(BaseModel):
    level: Literal["none", "possible", "imminent"]
    evidence_span: str | None
