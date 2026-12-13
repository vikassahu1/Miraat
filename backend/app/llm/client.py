"""The one interface every LLM call goes through."""

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from pydantic import BaseModel, ValidationError


@dataclass(frozen=True)
class CallStats:
    latency_ms: int
    # Unknown when the call failed before the provider reported usage.
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_usd: Decimal | None = None
    retries: int = 0


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    parsed: T
    raw_text: str
    stats: CallStats


class LLMError(Exception):
    def __init__(self, message: str, stats: CallStats | None = None) -> None:
        super().__init__(message)
        self.stats = stats


class LLMTimeout(LLMError):
    pass


class LLMOutputInvalid(LLMError):
    """The message quotes the model output, which can repeat user text, so never log it."""


class LLMClient(Protocol):
    async def generate_structured[T: BaseModel](
        self,
        *,
        schema: type[T],
        system: str,
        user: str,
        model: str,
        prompt_id: str,
        prompt_version: str,
        timeout_s: float,
    ) -> LLMResult[T]: ...


def input_hash(*, model: str, prompt_id: str, prompt_version: str, system: str, user: str) -> str:
    # Encoded as a list so that text moving between fields changes the hash.
    payload = json.dumps([model, prompt_id, prompt_version, system, user])
    return hashlib.sha256(payload.encode()).hexdigest()


def parse_output[T: BaseModel](schema: type[T], raw_text: str, stats: CallStats) -> LLMResult[T]:
    try:
        parsed = schema.model_validate_json(raw_text)
    except ValidationError as error:
        raise LLMOutputInvalid(str(error), stats) from error
    return LLMResult(parsed=parsed, raw_text=raw_text, stats=stats)
