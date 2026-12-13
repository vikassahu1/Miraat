from uuid import uuid4

from sqlalchemy import func, select

from tests.api.test_flow import DEPRESSED, start_consented_session


def post_turn(browser, session_id, key, text=DEPRESSED):
    return browser.post(
        f"/api/sessions/{session_id}/turns",
        json={"text": text},
        headers={"Idempotency-Key": key},
    )


def stored(db):
    from app.persistence.models import Session, Turn

    session = db.scalars(select(Session).where(Session.turn_count > 0)).one()
    turns = db.scalar(select(func.count()).select_from(Turn))
    return session.turn_count, session.belief, turns


def test_repeat_returns_the_first_reply_and_applies_nothing(browser, db, llm):
    session_id = start_consented_session(browser)
    key = str(uuid4())
    first = post_turn(browser, session_id, key)
    before = stored(db)
    calls = len(llm.prompt_ids)
    db.rollback()

    second = post_turn(browser, session_id, key)

    assert second.json() == first.json()
    assert stored(db) == before
    assert len(llm.prompt_ids) == calls


def test_repeat_that_missed_the_first_reply_is_rolled_back(browser, db, monkeypatch):
    """As when both requests look up the key before either has saved it."""
    from app.persistence import repositories

    session_id = start_consented_session(browser)
    key = str(uuid4())
    first = post_turn(browser, session_id, key)
    before = stored(db)
    db.rollback()
    lookup = repositories.get_turn_response
    misses = iter([None])
    monkeypatch.setattr(
        repositories, "get_turn_response", lambda *args: next(misses, lookup(*args))
    )

    second = post_turn(browser, session_id, key)

    assert second.json() == first.json()
    assert stored(db) == before


def test_each_new_key_is_a_new_turn(browser, db):
    session_id = start_consented_session(browser)

    post_turn(browser, session_id, str(uuid4()))
    post_turn(browser, session_id, str(uuid4()))

    assert stored(db)[0] == 2


def test_key_is_required_and_must_be_a_uuid(client, browser):
    session_id = start_consented_session(browser)
    client.cookies = browser.cookies
    headers = {"X-CSRF-Token": browser.cookies.get("miraat_csrf")}
    path = f"/api/sessions/{session_id}/turns"

    missing = client.post(path, json={"text": DEPRESSED}, headers=headers)
    malformed = post_turn(browser, session_id, "1")

    assert (missing.status_code, malformed.status_code) == (422, 422)
