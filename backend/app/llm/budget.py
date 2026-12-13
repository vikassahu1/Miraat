"""Limits on how long a turn may take and how much the model may cost."""

import time
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.llm.client import CallStats, LLMClient, LLMResult, LLMTimeout
from app.persistence import repositories
from app.settings import get_settings


class DeadlineClient:
    """Shortens each call's timeout so that all calls share one time budget."""

    def __init__(self, llm: LLMClient, budget_s: float) -> None:
        self._llm = llm
        self._deadline = time.monotonic() + budget_s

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
        remaining_s = self._deadline - time.monotonic()
        if remaining_s <= 0:
            raise LLMTimeout("the time budget is used up", CallStats(latency_ms=0))
        return await self._llm.generate_structured(
            schema=schema,
            system=system,
            user=user,
            model=model,
            prompt_id=prompt_id,
            prompt_version=prompt_version,
            timeout_s=min(timeout_s, remaining_s),
        )


def is_over_budget(db: DbSession, session_id: UUID, now: datetime) -> bool:
    """True once this session's tokens or today's spend (UTC) have reached their cap."""
    settings = get_settings()
    if repositories.count_session_tokens(db, session_id) >= settings.session_token_cap:
        return True
    if settings.daily_spend_cap_usd is None:
        return False
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return repositories.sum_spend_since(db, midnight) >= settings.daily_spend_cap_usd
