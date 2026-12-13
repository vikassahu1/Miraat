from datetime import date, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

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


class TurnInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=MAX_INPUT_CHARS)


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


class ResultView(BaseModel):
    id: UUID
    instrument_id: str
    instrument_name: str
    score: int
    max_score: int
    band: str
    summary: str
    safety_flags: list[str]
    helplines: list[Helpline]
    next_steps: str
    disclaimer: str
    created_at: datetime
