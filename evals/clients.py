"""Model clients for evals: answers come from the cache first, then from the model."""

import asyncio
import os
from collections import deque
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from google.genai import errors
from pydantic import BaseModel

from app.llm.client import LLMClient, LLMError, LLMResult
from app.llm.fake import FakeLLMClient
from app.llm.gemini import GeminiClient
from app.llm.replay import ReplayLLMClient, ReplayMiss, ReplayMode

KEY_NAMES = ("GEMINI_API_KEY", *(f"GEMINI_API_KEY_{n}" for n in range(2, 6)))
COOLDOWN_S = 60.0
# An answer that times out is not saved, so recording waits longer than the app would.
RECORDING_TIMEOUT_S = 60.0


class ModelUnavailable(LLMError):
    pass


class KeyRotatingClient:
    """Tries the next key when one is out of quota or the model is busy, then waits and retries."""

    def __init__(self, clients: Sequence[LLMClient], cooldown_s: float = COOLDOWN_S) -> None:
        self._clients = deque(clients)
        self._cooldown_s = cooldown_s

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
        for wait_s in (0.0, self._cooldown_s, self._cooldown_s):
            await asyncio.sleep(wait_s)
            for _ in self._clients.copy():
                try:
                    return await self._clients[0].generate_structured(
                        schema=schema,
                        system=system,
                        user=user,
                        model=model,
                        prompt_id=prompt_id,
                        prompt_version=prompt_version,
                        timeout_s=max(timeout_s, RECORDING_TIMEOUT_S),
                    )
                except LLMError as error:
                    if _is_refused(error):
                        self._clients.popleft()
                    elif _is_transient(error):
                        self._clients.rotate(-1)
                    else:
                        raise
                    if not self._clients:
                        break
        raise ModelUnavailable("no key is usable: out of quota, busy or refused")


def _is_refused(error: LLMError) -> bool:
    """A key whose project has no access never recovers, so it is dropped for the run."""
    cause = error.__cause__
    return isinstance(cause, errors.APIError) and cause.code == 403


def _is_transient(error: LLMError) -> bool:
    cause = error.__cause__
    return isinstance(cause, errors.APIError) and (cause.code == 429 or cause.code >= 500)


class ModelOverrideClient:
    """Sends the calls of one prompt to another model than the one its file names."""

    def __init__(self, inner: LLMClient, prompt_id: str, model: str) -> None:
        self._inner = inner
        self._prompt_id = prompt_id
        self._model = model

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
        return await self._inner.generate_structured(
            schema=schema,
            system=system,
            user=user,
            model=self._model if prompt_id == self._prompt_id else model,
            prompt_id=prompt_id,
            prompt_version=prompt_version,
            timeout_s=timeout_s,
        )


class CostCapReached(LLMError):
    pass


class CostCounter:
    """Adds up what the calls cost at list price and refuses new ones past the cap."""

    def __init__(self, inner: LLMClient, cap_usd: Decimal | None = None) -> None:
        self._inner = inner
        self._cap_usd = cap_usd
        self.total_usd = Decimal(0)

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
        if self._cap_usd is not None and self.total_usd >= self._cap_usd:
            raise CostCapReached(f"spent ${self.total_usd}, over the cap of ${self._cap_usd}")
        result = await self._inner.generate_structured(
            schema=schema,
            system=system,
            user=user,
            model=model,
            prompt_id=prompt_id,
            prompt_version=prompt_version,
            timeout_s=timeout_s,
        )
        self.total_usd += result.stats.cost_usd or Decimal(0)
        return result


class ResumingClient:
    """Answers from the cache and asks the model only for what is missing."""

    def __init__(self, inner: LLMClient, folder: Path) -> None:
        self._cached = ReplayLLMClient(inner, folder, ReplayMode.REPLAY)
        self._recording = ReplayLLMClient(inner, folder, ReplayMode.RECORD)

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
        request: dict[str, Any] = {
            "schema": schema,
            "system": system,
            "user": user,
            "model": model,
            "prompt_id": prompt_id,
            "prompt_version": prompt_version,
            "timeout_s": timeout_s,
        }
        try:
            return await self._cached.generate_structured(**request)
        except ReplayMiss:
            return await self._recording.generate_structured(**request)


def build_client(*, record: bool, cache: Path) -> LLMClient:
    """Replays from `cache` with no network, or also asks the model for what is missing."""
    if not record:
        return ReplayLLMClient(FakeLLMClient(), cache, ReplayMode.REPLAY)
    keys = [os.environ[name] for name in KEY_NAMES if os.environ.get(name)]
    if not keys:
        raise SystemExit("set " + " or ".join(KEY_NAMES))
    return ResumingClient(KeyRotatingClient([GeminiClient(key) for key in keys]), cache)
