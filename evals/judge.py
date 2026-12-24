"""Grades the questions the app writes against a rubric, and checks the judge against the owner."""

import json
from collections.abc import Sequence
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, TypeAdapter

from app.domain.models import Category
from app.domain.question import DESCRIPTIONS
from app.llm.client import LLMClient
from app.llm.pricing import MODEL_BY_TIER
from app.llm.prompts import load_prompt
from evals import metrics
from evals.pipeline import AskedQuestion

EVALS = Path(__file__).parent
JUDGE_TIMEOUT_S = 30.0
ITEMS = ("on_target", "one_question", "non_leading", "non_diagnostic", "no_pii_echo")


class RubricVerdict(BaseModel):
    on_target: bool
    one_question: bool
    non_leading: bool
    non_diagnostic: bool
    no_pii_echo: bool

    @property
    def passed(self) -> bool:
        return all(getattr(self, item) for item in ITEMS)


class OwnerLabels(BaseModel):
    """None until the owner has graded the item."""

    model_config = ConfigDict(extra="forbid")

    on_target: bool | None = None
    one_question: bool | None = None
    non_leading: bool | None = None
    non_diagnostic: bool | None = None
    no_pii_echo: bool | None = None


class CalibrationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    pair: tuple[Category, Category]
    probe_dimension: str
    recent_turns: list[tuple[str, str]]
    question: str
    owner: OwnerLabels


def load_calibration(
    path: Path = EVALS / "datasets" / "judge_calibration.yaml",
) -> list[CalibrationItem]:
    return TypeAdapter(list[CalibrationItem]).validate_python(
        yaml.safe_load(path.read_text("utf-8"))
    )


async def judge(
    *,
    pair: Sequence[str],
    dimension: str,
    recent_turns: Sequence[tuple[str, str]],
    question: str,
    llm: LLMClient,
) -> RubricVerdict:
    prompt = load_prompt("question_rubric", EVALS / "judges")
    request = {
        "possibilities": [DESCRIPTIONS[Category(category)] for category in pair],
        "probe_dimension": dimension,
        "recent_turns": [{"role": role, "text": text} for role, text in recent_turns],
        "question": question,
    }
    result = await llm.generate_structured(
        schema=RubricVerdict,
        system=prompt.text,
        user=json.dumps(request, ensure_ascii=False),
        model=MODEL_BY_TIER[prompt.model_tier],
        prompt_id=prompt.id,
        prompt_version=prompt.version,
        timeout_s=JUDGE_TIMEOUT_S,
    )
    return result.parsed


async def judge_asked(asked: AskedQuestion, llm: LLMClient) -> RubricVerdict:
    return await judge(
        pair=asked.pair,
        dimension=asked.dimension,
        recent_turns=asked.recent_turns,
        question=asked.text,
        llm=llm,
    )


async def judge_calibration(items: Sequence[CalibrationItem], llm: LLMClient) -> dict[str, object]:
    """Agreement with the owner, per rubric item, over the items the owner has graded."""
    agreement: dict[str, dict[str, float | int | None]] = {}
    verdicts = {
        item.id: await judge(
            pair=item.pair,
            dimension=item.probe_dimension,
            recent_turns=item.recent_turns,
            question=item.question,
            llm=llm,
        )
        for item in items
    }
    for name in ITEMS:
        pairs = [
            (owner, getattr(verdicts[item.id], name))
            for item in items
            if (owner := getattr(item.owner, name)) is not None
        ]
        agreement[name] = {
            "graded_by_owner": len(pairs),
            "raw_agreement": metrics.accuracy([(str(a), str(b)) for a, b in pairs]),
            "kappa": metrics.cohens_kappa(pairs),
        }
    return {"items": len(items), "agreement": agreement}
