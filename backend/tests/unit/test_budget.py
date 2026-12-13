import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session as DbSession

from app.llm.client import LLMTimeout
from app.settings import get_settings


@pytest.fixture
def db(sqlite_engine):
    with DbSession(sqlite_engine) as db:
        yield db


@pytest.fixture
def session(db):
    from app.persistence import repositories
    from app.persistence.models import Decision

    session = repositories.create_session(db, expires_at=datetime.now(UTC) + timedelta(hours=1))
    db.add(
        Decision(
            session_id=session.id,
            turn_no=1,
            stage="safety",
            valid=True,
            tokens_in=900,
            tokens_out=100,
            cost_usd=Decimal("0.5"),
        )
    )
    db.commit()
    return session


@pytest.mark.parametrize(
    ("token_cap", "spend_cap", "over"),
    [
        (1001, None, False),
        (1000, None, True),
        (1001, Decimal("0.6"), False),
        (1001, Decimal("0.5"), True),
    ],
)
def test_caps(db, session, monkeypatch, token_cap, spend_cap, over):
    from app.llm.budget import is_over_budget

    monkeypatch.setattr(get_settings(), "session_token_cap", token_cap)
    monkeypatch.setattr(get_settings(), "daily_spend_cap_usd", spend_cap)

    assert is_over_budget(db, session.id, datetime.now(UTC)) is over


def test_yesterdays_spend_does_not_count(db, session, monkeypatch):
    from app.llm.budget import is_over_budget

    monkeypatch.setattr(get_settings(), "daily_spend_cap_usd", Decimal("0.5"))

    assert is_over_budget(db, session.id, datetime.now(UTC) + timedelta(days=1)) is False


class Recording:
    async def generate_structured(self, **request):
        self.timeout_s = request["timeout_s"]


def _call(client, timeout_s):
    return asyncio.run(
        client.generate_structured(
            schema=None,
            system="",
            user="",
            model="",
            prompt_id="",
            prompt_version="",
            timeout_s=timeout_s,
        )
    )


def test_a_call_gets_no_more_than_the_time_left(backend_main):
    from app.llm.budget import DeadlineClient

    llm = Recording()

    _call(DeadlineClient(llm, 2.0), 6.0)

    assert 0 < llm.timeout_s <= 2.0


def test_no_call_is_made_once_the_time_is_used_up(backend_main):
    from app.llm.budget import DeadlineClient

    with pytest.raises(LLMTimeout):
        _call(DeadlineClient(Recording(), 0), 6.0)
