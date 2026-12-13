"""Runs one prompt and keeps what the decision log needs, whether or not it worked."""

from dataclasses import dataclass

import structlog
from pydantic import BaseModel

from app.llm.client import LLMClient, LLMError, LLMResult, input_hash
from app.llm.pricing import MODEL_BY_TIER
from app.llm.prompts import Prompt

log = structlog.get_logger()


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
