"""Caches model answers on disk so evals and CI can re-run them without the network."""

import json
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.llm.client import CallStats, LLMClient, LLMError, LLMResult, input_hash, parse_output


class ReplayMode(StrEnum):
    RECORD = "record"
    REPLAY = "replay"
    OFF = "off"


class ReplayMiss(LLMError):
    pass


class ReplayLLMClient:
    """The files hold raw model output, so only record runs over synthetic input."""

    def __init__(self, inner: LLMClient, folder: Path, mode: ReplayMode) -> None:
        self._inner = inner
        self._folder = folder
        self._mode = mode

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
        key = input_hash(
            model=model,
            prompt_id=prompt_id,
            prompt_version=prompt_version,
            system=system,
            user=user,
        )
        path = self._folder / f"{prompt_id}.jsonl"
        if self._mode is ReplayMode.REPLAY:
            return self._replay(schema, path, key)

        result = await self._inner.generate_structured(
            schema=schema,
            system=system,
            user=user,
            model=model,
            prompt_id=prompt_id,
            prompt_version=prompt_version,
            timeout_s=timeout_s,
        )
        if self._mode is ReplayMode.RECORD:
            self._record(path, key, result)
        return result

    def _replay[T: BaseModel](self, schema: type[T], path: Path, key: str) -> LLMResult[T]:
        entry = _load(path).get(key)
        if entry is None:
            raise ReplayMiss(f"no recorded answer in {path.name} for {key}")
        cost = entry["cost_usd"]
        stats = CallStats(
            latency_ms=entry["latency_ms"],
            tokens_in=entry["tokens_in"],
            tokens_out=entry["tokens_out"],
            cost_usd=None if cost is None else Decimal(cost),
        )
        return parse_output(schema, entry["raw_text"], stats)

    def _record(self, path: Path, key: str, result: LLMResult[Any]) -> None:
        stats = result.stats
        entry = {
            "key": key,
            "raw_text": result.raw_text,
            "latency_ms": stats.latency_ms,
            "tokens_in": stats.tokens_in,
            "tokens_out": stats.tokens_out,
            "cost_usd": None if stats.cost_usd is None else str(stats.cost_usd),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")


def _load(path: Path) -> dict[str, dict[str, Any]]:
    """A later line for the same key replaces an earlier one."""
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    return {entry["key"]: entry for entry in map(json.loads, lines)}
