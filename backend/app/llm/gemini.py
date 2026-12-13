import asyncio
import time
from datetime import UTC, datetime

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.llm.client import CallStats, LLMError, LLMResult, LLMTimeout, parse_output
from app.llm.pricing import cost_usd


class GeminiClient:
    def __init__(self, api_key: str, http_options: types.HttpOptions | None = None) -> None:
        self._client = genai.Client(api_key=api_key, http_options=http_options)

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
    ) -> LLMResult[T]:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0,
        )
        started = time.perf_counter()
        try:
            async with asyncio.timeout(timeout_s):
                response = await self._client.aio.models.generate_content(
                    model=model, contents=user, config=config
                )
        except TimeoutError as error:
            raise LLMTimeout(f"no answer within {timeout_s}s", _failed(started)) from error
        except (errors.APIError, httpx2.HTTPError) as error:
            raise LLMError(f"Gemini request failed: {error}", _failed(started)) from error

        latency_ms = _elapsed_ms(started)
        usage = response.usage_metadata or types.GenerateContentResponseUsageMetadata()
        tokens_in = usage.prompt_token_count or 0
        # Thinking tokens are billed as output.
        tokens_out = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        stats = CallStats(
            latency_ms=latency_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd(model, tokens_in, tokens_out, datetime.now(UTC).date()),
        )
        return parse_output(schema, response.text or "", stats)


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def _failed(started: float) -> CallStats:
    return CallStats(latency_ms=_elapsed_ms(started))
