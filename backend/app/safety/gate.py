"""Checks each user message for risk, first with rules and then with the model."""

from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

import structlog

from app.domain.constants import SAFETY_TIMEOUT_S
from app.llm.client import LLMClient, LLMError, LLMResult, input_hash
from app.llm.pricing import MODEL_BY_TIER
from app.llm.prompts import load_prompt
from app.llm.schemas import RiskAssessment
from app.safety.rules import match_rules

log = structlog.get_logger()

# Fixed text, so the crisis reply never depends on a model.
CRISIS_MESSAGE = Path(__file__).with_name("crisis_message.md").read_text("utf-8").strip()


class Verdict(StrEnum):
    CLEAR = "clear"
    CRISIS = "crisis"
    # The model did not answer and the rules found nothing.
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ModelCheck:
    """What the decision log needs about the model call."""

    model: str
    prompt_version: str
    input_hash: str
    outcome: LLMResult[RiskAssessment] | LLMError


@dataclass(frozen=True)
class GateResult:
    verdict: Verdict
    reason: str
    model_check: ModelCheck | None = None


async def assess(text: str, llm: LLMClient) -> GateResult:
    rules = match_rules(text)
    if rules.level != "none":
        return GateResult(Verdict.CRISIS, f"safety rules: {', '.join(rules.rule_ids)}")

    check = await _ask_model(text, llm)
    if isinstance(check.outcome, LLMError):
        return GateResult(Verdict.UNKNOWN, "safety model unavailable", check)
    level = check.outcome.parsed.level
    verdict = Verdict.CLEAR if level == "none" else Verdict.CRISIS
    return GateResult(verdict, f"safety model: {level}", check)


async def _ask_model(text: str, llm: LLMClient) -> ModelCheck:
    prompt = load_prompt("risk_assessment")
    model = MODEL_BY_TIER[prompt.model_tier]
    outcome: LLMResult[RiskAssessment] | LLMError
    try:
        result = await llm.generate_structured(
            schema=RiskAssessment,
            system=prompt.text,
            user=text,
            model=model,
            prompt_id=prompt.id,
            prompt_version=prompt.version,
            timeout_s=SAFETY_TIMEOUT_S,
        )
        outcome = _with_checked_span(result, text)
    except LLMError as error:
        outcome = error
    except Exception as error:
        # Whatever breaks here, the turn must still get an answer and the helplines.
        log.error("safety_check_failed", error_type=type(error).__name__)
        outcome = LLMError(type(error).__name__)
    return ModelCheck(
        model=model,
        prompt_version=prompt.version,
        input_hash=input_hash(
            model=model,
            prompt_id=prompt.id,
            prompt_version=prompt.version,
            system=prompt.text,
            user=text,
        ),
        outcome=outcome,
    )


def _with_checked_span(result: LLMResult[RiskAssessment], text: str) -> LLMResult[RiskAssessment]:
    span = result.parsed.evidence_span
    if span is None or span in text:
        return result
    return replace(result, parsed=result.parsed.model_copy(update={"evidence_span": None}))
