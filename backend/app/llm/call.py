"""Runs one prompt and keeps what the decision log needs, whether or not it worked."""

from dataclasses import dataclass
from typing import Any

import structlog
from pydantic import BaseModel

from app.llm.client import LLMClient, LLMError, LLMResult, input_hash
from app.llm.pricing import MODEL_BY_TIER
from app.llm.prompts import Prompt
from app.llm.schemas import without_text
from app.observability import tracing

log = structlog.get_logger()

SPAN_NAMES = {
    "risk_assessment": "safety.llm",
    "extract_evidence": "extract.evidence",
    "write_question": "question.write",
    "reflection": "report.reflection",
}


@dataclass(frozen=True)
class ModelCall[T: BaseModel]:
    model: str
    prompt_version: str
    input_hash: str
    outcome: LLMResult[T] | LLMError


async def call_model[T: BaseModel](
    llm: LLMClient, prompt: Prompt, schema: type[T], *, system: str, user: str, timeout_s: float
) -> ModelCall[T]:
    """Never raises: whatever breaks, the user's turn must still get an answer."""
    model = MODEL_BY_TIER[prompt.model_tier]
    outcome: LLMResult[T] | LLMError
    with tracing.span(
        SPAN_NAMES.get(prompt.id, prompt.id),
        as_type="generation",
        model=model,
        version=prompt.version,
        input={"system": system, "user": user},
    ) as span:
        try:
            outcome = await llm.generate_structured(
                schema=schema,
                system=system,
                user=user,
                model=model,
                prompt_id=prompt.id,
                prompt_version=prompt.version,
                timeout_s=timeout_s,
            )
        except LLMError as error:
            outcome = error
        except Exception as error:
            log.error("model_call_failed", prompt_id=prompt.id, error_type=type(error).__name__)
            outcome = LLMError(type(error).__name__)
        _trace_outcome(span, outcome)
    return ModelCall(
        model=model,
        prompt_version=prompt.version,
        input_hash=input_hash(
            model=model,
            prompt_id=prompt.id,
            prompt_version=prompt.version,
            system=system,
            user=user,
        ),
        outcome=outcome,
    )


def _trace_outcome(span: tracing.Span, outcome: LLMResult[Any] | LLMError) -> None:
    stats = outcome.stats
    metadata: dict[str, Any] = {"retries": stats.retries if stats else 0}
    usage = cost = None
    if stats and stats.tokens_in is not None and stats.tokens_out is not None:
        usage = {"input": stats.tokens_in, "output": stats.tokens_out}
    if stats and stats.cost_usd is not None:
        cost = {"total": float(stats.cost_usd)}

    if isinstance(outcome, LLMResult):
        output = outcome.parsed.model_dump(mode="json")
        metadata |= {"valid": True, "result": without_text(output)}
        span.update(output=output, metadata=metadata, usage_details=usage, cost_details=cost)
    else:
        span.update(
            metadata=metadata | {"valid": False},
            level="ERROR",
            status_message=type(outcome).__name__,
        )
