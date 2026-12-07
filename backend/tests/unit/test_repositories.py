from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.orm.exc import StaleDataError

from app.persistence.crypto import Crypto

EXPIRES_AT = datetime.now(UTC) + timedelta(days=1)


@pytest.fixture
def engine(backend_main):
    from app.persistence.models import Base

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    with DbSession(engine) as db:
        yield db


@pytest.fixture
def crypto():
    return Crypto([Fernet.generate_key().decode()])


def _make_user_with_result(db, crypto, email):
    from app.persistence import repositories
    from app.persistence.models import Result, User

    user = User(email=email, password_hash="unused")
    db.add(user)
    db.flush()
    session = repositories.create_session(db, expires_at=EXPIRES_AT, user_id=user.id)
    repositories.add_turn(db, crypto, session.id, "user", "private text")
    result = Result(
        session_id=session.id,
        user_id=user.id,
        instrument_id="phq9",
        instrument_version="1",
        score=3,
        band="minimal",
        report_enc=crypto.encrypt("report"),
    )
    db.add(result)
    db.flush()
    return user, session, result


def test_owner_reads_their_own_data(db, crypto):
    from app.persistence import repositories

    user, session, result = _make_user_with_result(db, crypto, "a@example.com")

    assert repositories.get_session(db, session.id, user.id) == session
    assert repositories.get_result(db, result.id, user.id) == result
    assert repositories.list_results_for_user(db, user.id) == [result]
    (turn,) = repositories.list_turns(db, session.id, user.id)
    assert crypto.decrypt(turn.content_enc) == "private text"
    assert turn.key_id == crypto.key_id


def test_another_user_reads_nothing(db, crypto):
    from app.persistence import repositories

    user_a, _, result_a = _make_user_with_result(db, crypto, "a@example.com")
    _, session_b, result_b = _make_user_with_result(db, crypto, "b@example.com")

    assert repositories.get_result(db, result_b.id, user_a.id) is None
    assert repositories.list_results_for_user(db, user_a.id) == [result_a]
    for intruder in (user_a.id, None):
        assert repositories.get_session(db, session_b.id, intruder) is None
        assert repositories.list_turns(db, session_b.id, intruder) == []


def test_turns_are_numbered_in_order(db, crypto):
    from app.persistence import repositories

    session = repositories.create_session(db, expires_at=EXPIRES_AT)
    repositories.add_turn(db, crypto, session.id, "user", "first")
    repositories.add_turn(db, crypto, session.id, "assistant", "second")

    turns = repositories.list_turns(db, session.id, None)
    assert [turn.turn_no for turn in turns] == [1, 2]


def test_stale_session_update_is_rejected(engine, db):
    from app.domain.models import SessionState
    from app.persistence import repositories

    session_id = repositories.create_session(db, expires_at=EXPIRES_AT).id
    db.commit()
    stale = repositories.get_session(db, session_id, None)
    assert stale.version == 1

    with DbSession(engine) as other:
        repositories.get_session(other, session_id, None).state = SessionState.INTAKE
        other.commit()

    stale.state = SessionState.ABANDONED
    with pytest.raises(StaleDataError):
        db.flush()
