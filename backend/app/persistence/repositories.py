"""Queries for the v3 tables. Callers own the transaction and commit."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session as DbSession

from app.persistence.crypto import Crypto
from app.persistence.models import (
    Decision,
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
        belief=session.belief,
        final_category=session.final_category,
        expires_at=expires_at,
    )
    db.add(rotated)
    db.flush()
    for child in (Turn, Decision, QuestionnaireResponse):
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
