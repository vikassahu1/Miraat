"""Loads the questionnaires in data/ and rejects any whose numbers do not add up."""

from datetime import date
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

DATA_DIR = Path(__file__).parent / "data"


class _Data(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Option(_Data):
    label: str
    score: int = Field(ge=0)


class Item(_Data):
    id: str
    text: str
    options: list[Option] = Field(min_length=2)

    @property
    def scores(self) -> set[int]:
        return {option.score for option in self.options}

    @model_validator(mode="after")
    def _scores_are_unique(self) -> Self:
        if len(self.scores) != len(self.options):
            raise ValueError(f"item {self.id}: two options share a score")
        return self


class Scoring(_Data):
    type: Literal["sum"]


class Band(_Data):
    min: int
    max: int
    label: str
    summary: str


class SafetyItem(_Data):
    item_id: str
    greater_than: int
    flag: str


class Instrument(_Data):
    id: str
    version: str
    name: str
    category: Literal["depression", "anxiety", "trauma", "alcohol", "drug_use"]
    stem: str
    items: list[Item] = Field(min_length=1)
    scoring: Scoring
    bands: list[Band] = Field(min_length=1)
    safety_items: list[SafetyItem] = []
    source_url: str = Field(pattern=r"^https://")
    accessed: date
    licence_note: str = Field(min_length=1)

    @property
    def min_score(self) -> int:
        return sum(min(item.scores) for item in self.items)

    @property
    def max_score(self) -> int:
        return sum(max(item.scores) for item in self.items)

    @model_validator(mode="after")
    def _is_consistent(self) -> Self:
        item_ids = {item.id for item in self.items}
        if len(item_ids) != len(self.items):
            raise ValueError("item ids are not unique")
        if unknown := {rule.item_id for rule in self.safety_items} - item_ids:
            raise ValueError(f"safety rules name unknown items: {sorted(unknown)}")
        next_score = self.min_score
        for band in self.bands:
            if band.min != next_score or band.max < band.min:
                raise ValueError(f"band '{band.label}' leaves a gap or overlaps")
            next_score = band.max + 1
        if next_score != self.max_score + 1:
            raise ValueError("bands do not end at the highest possible score")
        return self


def load_instruments(directory: Path = DATA_DIR) -> dict[str, Instrument]:
    instruments = {}
    for path in sorted(directory.glob("*.yaml")):
        instrument = Instrument.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        if instrument.id != path.stem:
            raise ValueError(f"{path.name} declares the id '{instrument.id}'")
        instruments[instrument.id] = instrument
    if not instruments:
        raise ValueError(f"no instruments found in {directory}")
    return instruments


def instrument_for_category(
    instruments: dict[str, Instrument], category: str | None
) -> Instrument | None:
    return next((i for i in instruments.values() if i.category == category), None)
