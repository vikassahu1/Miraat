"""Queries for the v3 tables. Callers own the transaction and commit."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session as DbSession

from app.domain.models import SessionState
from app.domain.state_machine import transition
from app.instruments.registry import Instrument
from app.instruments.scoring import ScoreResult
from app.persistence.crypto import Crypto
from app.persistence.models import (
    Decision,
    IdempotencyKey,
    QuestionnaireResponse,
    Result,
    Session,
    Turn,
    User,
)


def create_session(db: DbSession, *, expires_at: datetime, user_id: UUID | None = None) -> Session:
    session = Session(user_id=user_id, expires_at=expires_at)
    db.add(session)
    db.flush()
    return session


def get_session(db: DbSession, session_id: UUID, user_id: UUID | None) -> Session | None:
    """Returns the session only to its owner. A user_id of None matches anonymous sessions."""
    return db.scalar(select(Session).where(Session.id == session_id, Session.user_id == user_id))


def add_turn(
    db: DbSession,
    crypto: Crypto,
    session_id: UUID,
    role: Literal["user", "assistant"],
    content: str,
) -> Turn:
    last_turn_no = db.scalar(select(func.max(Turn.turn_no)).where(Turn.session_id == session_id))
    turn = Turn(
        session_id=session_id,
        turn_no=(last_turn_no or 0) + 1,
        role=role,
        content_enc=crypto.encrypt(content),
        key_id=crypto.key_id,
    )
    db.add(turn)
    db.flush()
    return turn


def list_turns(db: DbSession, session_id: UUID, user_id: UUID | None) -> list[Turn]:
    query = (
        select(Turn)
        .join(Session, Session.id == Turn.session_id)
        .where(Turn.session_id == session_id, Session.user_id == user_id)
        .order_by(Turn.turn_no)
    )
    return list(db.scalars(query))


def get_turn_response(db: DbSession, session_id: UUID, key: UUID) -> str | None:
    """The encrypted reply already given for this key, if any."""
    stored = db.get(IdempotencyKey, (session_id, key))
    return stored.response_enc if stored else None


def save_turn_response(db: DbSession, session_id: UUID, key: UUID, response_enc: str) -> None:
    db.add(IdempotencyKey(session_id=session_id, key=key, response_enc=response_enc))


def count_session_tokens(db: DbSession, session_id: UUID) -> int:
    tokens = func.coalesce(Decision.tokens_in, 0) + func.coalesce(Decision.tokens_out, 0)
    query = select(func.sum(tokens)).where(Decision.session_id == session_id)
    return db.scalar(query) or 0


def sum_spend_since(db: DbSession, since: datetime) -> Decimal:
    query = select(func.sum(Decision.cost_usd)).where(Decision.created_at >= since)
    return db.scalar(query) or Decimal(0)


def list_results_for_user(db: DbSession, user_id: UUID) -> list[Result]:
    query = select(Result).where(Result.user_id == user_id).order_by(Result.created_at.desc())
    return list(db.scalars(query))


def get_result(db: DbSession, result_id: UUID, user_id: UUID) -> Result | None:
    return db.scalar(select(Result).where(Result.id == result_id, Result.user_id == user_id))


def get_live_session(db: DbSession, session_id: UUID, now: datetime) -> Session | None:
    """Looks a session up by its cookie value, which is the credential for anonymous sessions."""
    return db.scalar(select(Session).where(Session.id == session_id, Session.expires_at > now))


def rotate_session(
    db: DbSession, session: Session, *, user_id: UUID | None, expires_at: datetime
) -> Session:
    """Moves a session and everything under it to a new id, so the old cookie stops working."""
    rotated = Session(
        user_id=user_id,
        state=session.state,
        consent_version=session.consent_version,
        consented_at=session.consented_at,
        turn_count=session.turn_count,
        off_topic_count=session.off_topic_count,
        belief=session.belief,
        final_category=session.final_category,
        expires_at=expires_at,
    )
    db.add(rotated)
    db.flush()
    for child in (Turn, Decision, QuestionnaireResponse, IdempotencyKey):
        db.execute(
            update(child).where(child.session_id == session.id).values(session_id=rotated.id)
        )
    db.execute(
        update(Result)
        .where(Result.session_id == session.id)
        .values(session_id=rotated.id, user_id=user_id)
    )
    db.delete(session)
    db.flush()
    return rotated


def create_user(db: DbSession, *, email: str, password_hash: str) -> User:
    user = User(email=email, password_hash=password_hash)
    db.add(user)
    db.flush()
    return user


def get_user(db: DbSession, user_id: UUID) -> User | None:
    return db.get(User, user_id)


def get_user_by_email(db: DbSession, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def delete_user(db: DbSession, user_id: UUID) -> None:
    db.execute(delete(User).where(User.id == user_id))


def list_sessions_for_user(db: DbSession, user_id: UUID) -> list[Session]:
    query = select(Session).where(Session.user_id == user_id).order_by(Session.created_at)
    return list(db.scalars(query))


def delete_result(db: DbSession, result_id: UUID, user_id: UUID) -> bool:
    deleted = db.execute(delete(Result).where(Result.id == result_id, Result.user_id == user_id))
    return deleted.rowcount > 0


def move_session(db: DbSession, session: Session, to_state: SessionState, reason: str) -> None:
    change = transition(session.state, to_state, reason)
    session.state = change.target
    db.add(
        Decision(
            session_id=session.id,
            turn_no=session.turn_count,
            stage="transition",
            output_json={
                "from": change.source.value,
                "to": change.target.value,
                "reason": change.reason,
            },
            valid=True,
        )
    )


def save_answer(
    db: DbSession, session_id: UUID, instrument: Instrument, item_id: str, value: int
) -> None:
    answer = db.scalar(
        select(QuestionnaireResponse).where(
            QuestionnaireResponse.session_id == session_id,
            QuestionnaireResponse.instrument_id == instrument.id,
            QuestionnaireResponse.item_id == item_id,
        )
    )
    if answer is None:
        db.add(
            QuestionnaireResponse(
                session_id=session_id,
                instrument_id=instrument.id,
                instrument_version=instrument.version,
                item_id=item_id,
                value=value,
            )
        )
    else:
        answer.value = value
    db.flush()


def get_answers(db: DbSession, session_id: UUID, instrument_id: str) -> dict[str, int]:
    query = select(QuestionnaireResponse).where(
        QuestionnaireResponse.session_id == session_id,
        QuestionnaireResponse.instrument_id == instrument_id,
    )
    return {answer.item_id: answer.value for answer in db.scalars(query)}


def create_result(
    db: DbSession,
    crypto: Crypto,
    session: Session,
    instrument: Instrument,
    scored: ScoreResult,
    report: str,
) -> Result:
    result = Result(
        session_id=session.id,
        user_id=session.user_id,
        instrument_id=instrument.id,
        instrument_version=instrument.version,
        score=scored.total,
        band=scored.band.label,
        safety_flags=scored.safety_flags,
        report_enc=crypto.encrypt(report),
    )
    db.add(result)
    db.flush()
    return result


def get_session_result(db: DbSession, session_id: UUID) -> Result | None:
    return db.scalar(select(Result).where(Result.session_id == session_id))


def get_result_for_caller(
    db: DbSession, result_id: UUID, session_id: UUID, user_id: UUID | None
) -> Result | None:
    """A result belongs to the session that produced it, or to the account that owns it."""
    owned = Result.session_id == session_id
    if user_id is not None:
        owned = or_(owned, Result.user_id == user_id)
    return db.scalar(select(Result).where(Result.id == result_id, owned))
