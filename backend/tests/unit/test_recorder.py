from datetime import UTC, datetime, timedelta
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.llm.client import CallStats, LLMOutputInvalid, LLMResult

USER_TEXT = "I have not slept since the accident"


class Evidence(BaseModel):
    category: str
    support: float
    quote: str | None


class TurnEvidence(BaseModel):
    evidence: list[Evidence]


def _record(sqlite_engine, outcome):
    from app.llm.recorder import record_call
    from app.persistence import repositories
    from app.persistence.models import Decision

    with DbSession(sqlite_engine) as db:
        session = repositories.create_session(db, expires_at=datetime.now(UTC) + timedelta(days=1))
        record_call(
            db,
            session_id=session.id,
            turn_no=1,
            stage="extraction",
            model="model",
            prompt_version="1",
            input_hash="a" * 64,
            outcome=outcome,
        )
        db.commit()
        return db.scalars(select(Decision)).one()


def test_answer_is_recorded_without_the_quoted_text(sqlite_engine):
    parsed = TurnEvidence(evidence=[Evidence(category="trauma", support=0.5, quote=USER_TEXT)])
    stats = CallStats(latency_ms=40, tokens_in=100, tokens_out=20, cost_usd=Decimal("0.000080"))

    row = _record(sqlite_engine, LLMResult(parsed=parsed, raw_text="", stats=stats))

    assert row.output_json == {"evidence": [{"category": "trauma", "support": 0.5}]}
    assert row.valid
    assert (row.latency_ms, row.tokens_in, row.tokens_out) == (40, 100, 20)
    assert row.cost_usd == Decimal("0.000080")


def test_failed_call_keeps_only_the_kind_of_error(sqlite_engine):
    error = LLMOutputInvalid(f"bad value: {USER_TEXT}", CallStats(latency_ms=40))

    row = _record(sqlite_engine, error)

    assert row.output_json == {"error": "LLMOutputInvalid"}
    assert not row.valid
    assert row.latency_ms == 40
    assert row.cost_usd is None
