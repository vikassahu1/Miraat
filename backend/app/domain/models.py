from datetime import date, datetime
from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.constants import MAX_INPUT_CHARS


class SessionState(StrEnum):
    CONSENT = "consent"
    INTAKE = "intake"
    REFINE = "refine"
    INSTRUMENT = "instrument"
    REPORT = "report"
    CRISIS = "crisis"
    OUT_OF_SCOPE = "out_of_scope"
    ABANDONED = "abandoned"


class Category(StrEnum):
    """Ties between categories are broken in this order."""

    DEPRESSION = "depression"
    ANXIETY = "anxiety"
    TRAUMA = "trauma"
    ALCOHOL = "alcohol"
    DRUG_USE = "drug_use"
    BIPOLAR = "bipolar"
    SOCIAL_ANXIETY = "social_anxiety"
    OCD = "ocd"
    EATING = "eating"
    PSYCHOSIS = "psychosis"
    PERSONALITY = "personality"
    NEURODEVELOPMENTAL = "neurodevelopmental"
    IMPULSE_CONTROL = "impulse_control"


class TurnInput(BaseModel):
    """Either a message, or the pick between the two screenings that were offered."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str | None = Field(default=None, min_length=1, max_length=MAX_INPUT_CHARS)
    choice: Category | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        if (self.text is None) == (self.choice is None):
            raise ValueError("send either text or choice")
        return self


class Helpline(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    region: Literal["india", "international"]
    description: str
    number: str | None = None
    alternative_number: str | None = None
    website: str | None = None
    source_url: str = Field(pattern=r"^https://")
    verified_on: date


class TurnOutput(BaseModel):
    assistant_message: str
    state: SessionState
    turns_used: int
    max_turns: int
    # Set when the safety model did not answer, so the helplines should be shown.
    resources_banner: bool
    helplines: list[Helpline]
    # Filled while the user has to pick one of two screenings.
    choices: list[Category]
    # Set when the budget is spent and replies come from templates.
    degraded: bool


class OptionView(BaseModel):
    label: str
    score: int


class ItemView(BaseModel):
    id: str
    text: str
    options: list[OptionView]
    answer: int | None


class QuestionnaireView(BaseModel):
    instrument_id: str
    version: str
    name: str
    stem: str
    items: list[ItemView]


class ReportSection(BaseModel):
    heading: str
    body: str


class ResultView(BaseModel):
    id: UUID
    instrument_id: str
    instrument_name: str
    score: int
    max_score: int
    band: str
    sections: list[ReportSection]
    safety_flags: list[str]
    helplines: list[Helpline]
    created_at: datetime
