import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session as DbSession

from tests.api.test_flow import DEPRESSED, send, start_consented_session


@pytest.fixture
def parallel_change(app, sqlite_engine, llm):
    """Bumps the session version while the turn is still waiting for the model."""
    from app.persistence.db import get_db

    requests = []

    def get_test_db():
        with DbSession(sqlite_engine) as db:
            requests.append(db)
            yield db

    answer = llm.generate_structured

    async def answer_after_a_change(**request):
        if request["prompt_id"] == "risk_assessment":
            requests[-1].execute(text("UPDATE sessions SET version = version + 1"))
        return await answer(**request)

    def start():
        app.dependency_overrides[get_db] = get_test_db
        llm.generate_structured = answer_after_a_change

    return start


def test_stale_turn_is_refused_and_leaves_nothing(browser, db, parallel_change):
    from app.persistence.models import Turn

    session_id = start_consented_session(browser)
    parallel_change()

    response = send(browser, session_id, DEPRESSED)

    assert response.status_code == 409
    assert "Try again" in response.json()["detail"]
    assert db.scalar(select(func.count()).select_from(Turn)) == 0
