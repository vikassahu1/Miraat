"""Decides what happens after a turn. The model has no say beyond the evidence it reported."""

import math
from collections.abc import Set
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from app.domain.constants import DELTA, MAX_TURNS, OFF_TOPIC_LIMIT, TAU
from app.domain.models import Category, SessionState


class ProbeDimension(StrEnum):
    DURATION = "duration"
    TRIGGERS = "triggers"
    PHYSICAL = "physical"
    SOCIAL = "social"
    MOOD = "mood"


class _PairDimensions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    categories: tuple[Category, Category]
    dimensions: list[ProbeDimension]


class _DimensionTable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default: list[ProbeDimension]
    pairs: list[_PairDimensions]


DIMENSIONS = _DimensionTable.model_validate(
    yaml.safe_load(Path(__file__).with_name("probe_dimensions.yaml").read_text("utf-8"))
)


@dataclass(frozen=True)
class ProbeTarget:
    pair: tuple[Category, Category]
    dimension: ProbeDimension


@dataclass(frozen=True)
class Continue:
    probe_target: ProbeTarget


@dataclass(frozen=True)
class Screen:
    category: Category


@dataclass(frozen=True)
class OfferTop2:
    categories: tuple[Category, Category]


@dataclass(frozen=True)
class OutOfScope:
    reason: str


Decision = Continue | Screen | OfferTop2 | OutOfScope


def top_two(probabilities: dict[str, float], covered: Set[str]) -> tuple[Category, Category]:
    """A tie goes to the category that has a questionnaire."""
    first, second, *_ = sorted(
        Category,
        key=lambda category: (-probabilities[category], category not in covered),
    )
    return first, second


def decide(
    state: SessionState,
    probabilities: dict[str, float],
    turn_count: int,
    off_topic_count: int,
    covered: Set[str],
) -> Decision:
    """`covered` holds the categories that have a questionnaire."""
    if state not in (SessionState.INTAKE, SessionState.REFINE):
        raise ValueError(f"no decision to make in state {state.value}")
    if off_topic_count >= OFF_TOPIC_LIMIT:
        return OutOfScope("off topic")

    first, second = top_two(probabilities, covered)
    top = probabilities[first]
    if top >= TAU and top - probabilities[second] >= DELTA:
        return Screen(first) if first in covered else OutOfScope("category not covered")

    if turn_count < MAX_TURNS:
        return Continue(ProbeTarget((first, second), _dimension((first, second), turn_count)))

    uniform = 1 / len(probabilities)
    if top <= uniform or math.isclose(top, uniform):
        return OutOfScope("no evidence")
    if first in covered and second in covered:
        return OfferTop2((first, second))
    return OutOfScope("turn limit without a clear category")


def _dimension(pair: tuple[Category, Category], turn_count: int) -> ProbeDimension:
    dimensions = next(
        (entry.dimensions for entry in DIMENSIONS.pairs if set(entry.categories) == set(pair)),
        DIMENSIONS.default,
    )
    return dimensions[(turn_count - 1) % len(dimensions)]
