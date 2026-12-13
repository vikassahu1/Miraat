"""Writes one decisions row per LLM call. The table never holds user text."""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session as DbSession

from app.llm.call import ModelCall
from app.llm.client import LLMError, LLMResult
from app.persistence.models import Decision, Session

# Schema fields that carry free text. Add any new one here.
TEXT_FIELDS = frozenset({"quote", "quotes", "evidence_span", "question", "text"})


def record_call(
    db: DbSession,
    *,
    session_id: UUID,
    turn_no: int,
    stage: str,
    model: str,
    prompt_version: str,
    input_hash: str,
    outcome: LLMResult[Any] | LLMError,
    retries: int = 0,
    fallback_used: bool = False,
) -> None:
    """The caller commits, as with the repositories."""
    if isinstance(outcome, LLMResult):
        output = _without_text(outcome.parsed.model_dump(mode="json"))
    else:
        # The message can quote user text, so only the kind of failure is kept.
        output = {"error": type(outcome).__name__}
    stats = outcome.stats
    db.add(
        Decision(
            session_id=session_id,
            turn_no=turn_no,
            stage=stage,
            model=model,
            prompt_version=prompt_version,
            input_hash=input_hash,
            output_json=output,
            valid=isinstance(outcome, LLMResult),
            retries=retries + (stats.retries if stats else 0),
            fallback_used=fallback_used,
            latency_ms=stats.latency_ms if stats else None,
            tokens_in=stats.tokens_in if stats else None,
            tokens_out=stats.tokens_out if stats else None,
            cost_usd=stats.cost_usd if stats else None,
        )
    )


def record_model_call(
    db: DbSession,
    session: Session,
    stage: str,
    call: ModelCall[Any],
    *,
    retries: int = 0,
    fallback_used: bool = False,
) -> None:
    record_call(
        db,
        session_id=session.id,
        turn_no=session.turn_count,
        stage=stage,
        model=call.model,
        prompt_version=call.prompt_version,
        input_hash=call.input_hash,
        outcome=call.outcome,
        retries=retries,
        fallback_used=fallback_used,
    )


def _without_text(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_text(item) for key, item in value.items() if key not in TEXT_FIELDS}
    if isinstance(value, list):
        return [_without_text(item) for item in value]
    return value
