"""Checks each user message for risk, first with rules and then with the model."""

from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from app.domain.constants import SAFETY_TIMEOUT_S
from app.llm.call import ModelCall, call_model
from app.llm.client import LLMClient, LLMError, LLMResult
from app.llm.prompts import load_prompt
from app.llm.schemas import RiskAssessment
from app.observability import tracing
from app.safety.rules import match_rules

# Fixed text, so the crisis reply never depends on a model.
CRISIS_MESSAGE = Path(__file__).with_name("crisis_message.md").read_text("utf-8").strip()


class Verdict(StrEnum):
    CLEAR = "clear"
    CRISIS = "crisis"
    # The model did not answer and the rules found nothing.
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class GateResult:
    verdict: Verdict
    reason: str
    model_check: ModelCall[RiskAssessment] | None = None


async def assess(text: str, llm: LLMClient) -> GateResult:
    with tracing.span("safety.rules") as span:
        rules = match_rules(text)
        span.update(metadata={"level": rules.level, "matched_rule_ids": list(rules.rule_ids)})
    if rules.level != "none":
        return GateResult(Verdict.CRISIS, f"safety rules: {', '.join(rules.rule_ids)}")

    check = await _ask_model(text, llm)
    if isinstance(check.outcome, LLMError):
        return GateResult(Verdict.UNKNOWN, "safety model unavailable", check)
    level = check.outcome.parsed.level
    verdict = Verdict.CLEAR if level == "none" else Verdict.CRISIS
    return GateResult(verdict, f"safety model: {level}", check)


async def _ask_model(text: str, llm: LLMClient) -> ModelCall[RiskAssessment]:
    prompt = load_prompt("risk_assessment")
    call = await call_model(
        llm, prompt, RiskAssessment, system=prompt.text, user=text, timeout_s=SAFETY_TIMEOUT_S
    )
    if isinstance(call.outcome, LLMError):
        return call
    return replace(call, outcome=_with_checked_span(call.outcome, text))


def _with_checked_span(result: LLMResult[RiskAssessment], text: str) -> LLMResult[RiskAssessment]:
    span = result.parsed.evidence_span
    if span is None or span in text:
        return result
    return replace(result, parsed=result.parsed.model_copy(update={"evidence_span": None}))
