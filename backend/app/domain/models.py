from datetime import datetime
from enum import StrEnum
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


class TurnOutput(BaseModel):
    assistant_message: str
    state: SessionState
    turns_used: int
    max_turns: int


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
    next_steps: str
    disclaimer: str
    created_at: datetime
