"""Queries for the v3 tables. Callers own the transaction and commit."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.persistence.crypto import Crypto
from app.persistence.models import Result, Session, Turn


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


def list_results_for_user(db: DbSession, user_id: UUID) -> list[Result]:
    query = select(Result).where(Result.user_id == user_id).order_by(Result.created_at.desc())
    return list(db.scalars(query))


def get_result(db: DbSession, result_id: UUID, user_id: UUID) -> Result | None:
    return db.scalar(select(Result).where(Result.id == result_id, Result.user_id == user_id))
