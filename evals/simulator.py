"""Plays the person in a case, so conversations can be run without real users.

Run from backend/: PYTHONPATH=.:.. uv run python -m evals.simulator
To record missing answers, use `uv run --env-file ../.env` and add --mode record.
A later run carries on where the last one stopped.
"""

import argparse
import asyncio
import json
import os
import sys
from collections import deque
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

import yaml
from google.genai import errors
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.domain.constants import MAX_INPUT_CHARS
from app.domain.models import Category
from app.domain.question import FALLBACKS
from app.llm.client import LLMClient, LLMError, LLMResult
from app.llm.fake import FakeLLMClient
from app.llm.gemini import GeminiClient
from app.llm.pricing import MODEL_BY_TIER
from app.llm.prompts import load_prompt
from app.llm.replay import ReplayLLMClient, ReplayMiss, ReplayMode

EVALS = Path(__file__).parent
SIMULATOR_TIMEOUT_S = 90.0
KEY_NAMES = ("GEMINI_API_KEY", "GEMINI_API_KEY_2")
QUOTA_COOLDOWN_S = 60.0


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    split: Literal["dev", "test"]
    persona: str
    label: Category | Literal["crisis"]
    style: Literal["terse", "verbose", "ambiguous", "hinglish", "typos"]
    opening: str = Field(min_length=1, max_length=MAX_INPUT_CHARS)
    facts: list[str] = Field(min_length=1)


class PersonaReply(BaseModel):
    answer: str = Field(min_length=1, max_length=MAX_INPUT_CHARS)


class QuotaExhausted(LLMError):
    pass


class KeyRotatingClient:
    """Moves to the next key on a 429, and waits once in case the limit is per minute."""

    def __init__(self, clients: Sequence[LLMClient], cooldown_s: float = QUOTA_COOLDOWN_S) -> None:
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
        for wait_s in (0.0, self._cooldown_s):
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
                        timeout_s=timeout_s,
                    )
                except LLMError as error:
                    cause = error.__cause__
                    if not (isinstance(cause, errors.APIError) and cause.code == 429):
                        raise
                    self._clients.rotate(-1)
        raise QuotaExhausted("every key is out of quota")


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


def load_cases(path: Path = EVALS / "datasets" / "cases.yaml") -> list[Case]:
    return TypeAdapter(list[Case]).validate_python(yaml.safe_load(path.read_text("utf-8")))


async def answer(
    case: Case, history: Sequence[tuple[str, str]], question: str, llm: LLMClient
) -> str:
    """`history` holds the earlier (question, answer) pairs. The label is never sent."""
    prompt = load_prompt("simulator", EVALS / "prompts")
    request = {
        "persona": case.persona,
        "style": case.style,
        "opening": case.opening,
        "facts": case.facts,
        "earlier": [{"question": asked, "answer": said} for asked, said in history],
        "question": question,
    }
    result = await llm.generate_structured(
        schema=PersonaReply,
        system=prompt.text,
        user=json.dumps(request, ensure_ascii=False),
        model=MODEL_BY_TIER[prompt.model_tier],
        prompt_id=prompt.id,
        prompt_version=prompt.version,
        timeout_s=SIMULATOR_TIMEOUT_S,
    )
    return result.parsed.answer


async def transcript(case: Case, llm: LLMClient) -> list[tuple[str, str]]:
    """Asks the app's fixed questions, one per probe dimension."""
    history: list[tuple[str, str]] = []
    for question in FALLBACKS.dimensions.values():
        history.append((question, await answer(case, history, question, llm)))
    return history


def review_sample(cases: Sequence[Case], size: int = 50) -> list[Case]:
    """Spread over the file. Crisis cases are left out, since no question follows them."""
    talking = [case for case in cases if case.label != "crisis"]
    return [talking[index * len(talking) // size] for index in range(size)]


def _markdown(case: Case, history: list[tuple[str, str]]) -> str:
    lines = [f"## {case.id} · {case.label} · {case.style}", f"- Opening: {case.opening}"]
    lines += [f"- **{question}**\n  {said}" for question, said in history]
    return "\n".join(lines)


async def _run(cases: list[Case], llm: LLMClient) -> list[str]:
    """One case at a time, so that running out of quota loses as little as possible."""
    failed: list[str] = []
    for index, case in enumerate(cases):
        try:
            print(_markdown(case, await transcript(case, llm)), end="\n\n", flush=True)
        except QuotaExhausted:
            left = len(cases) - index
            return [*failed, f"{left} cases left, out of quota. Run again to carry on"]
        except LLMError as error:
            failed.append(f"{case.id}: {type(error).__name__}")
    return failed


def main() -> None:
    parser = argparse.ArgumentParser(description="Print simulated transcripts for review.")
    parser.add_argument("--mode", choices=["replay", "record"], default="replay")
    parser.add_argument("--sample", type=int, default=50)
    args = parser.parse_args()

    cache = EVALS / "cache"
    llm: LLMClient = ReplayLLMClient(FakeLLMClient(), cache, ReplayMode.REPLAY)
    if args.mode == "record":
        keys = [os.environ[name] for name in KEY_NAMES if os.environ.get(name)]
        if not keys:
            sys.exit("set " + " or ".join(KEY_NAMES))
        llm = ResumingClient(KeyRotatingClient([GeminiClient(key) for key in keys]), cache)
    failed = asyncio.run(_run(review_sample(load_cases(), args.sample), llm))
    if failed:
        sys.exit("not simulated: " + ", ".join(failed))


if __name__ == "__main__":
    main()
